from decimal import Decimal
from pathlib import Path
from typing import Optional

import jwt
import psycopg
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from psycopg.rows import dict_row
from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config import auth_required, conninfo, token_minutes
from app.fees import calculate_fee
from app.security import create_token, decode_token, dummy_hash, verify_password

MIN_AMOUNT = Decimal("10")
MAX_AMOUNT = Decimal("1000")
STATUSES = {"PENDING", "PAID", "FAILED", "CANCELLED"}
STATIC_DIR = Path(__file__).parent / "static"

app = FastAPI(title="Wiremit Transfers Service", version="1.1.0")
bearer = HTTPBearer(auto_error=False)


# helpers

def get_conn():
    conn = psycopg.connect(conninfo(), row_factory=dict_row)
    try:
        yield conn
    finally:
        conn.close()


def serialize(row: dict) -> dict:
    """Money is returned as strings ("103.00") to avoid float rounding"""
    return {
        "id": row["id"],
        "customerId": row["customer_id"],
        "recipientId": row["recipient_id"],
        "amount": f"{row['amount']:.2f}",
        "fee": f"{row['fee']:.2f}",
        "total": f"{row['total']:.2f}",
        "status": row["status"],
        "createdAt": row["created_at"].isoformat(),
    }


def error(status: int, message: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": message})


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    details = []
    for e in exc.errors():
        field = ".".join(str(p) for p in e["loc"] if p not in ("body", "path", "query"))
        message = e["msg"].removeprefix("Value error, ")
        details.append({"field": field, "message": message})
    return JSONResponse(status_code=400, content={"error": "invalid input", "details": details})


@app.exception_handler(StarletteHTTPException)
async def http_handler(request: Request, exc: StarletteHTTPException):
    return JSONResponse(status_code=exc.status_code, content={"error": str(exc.detail)}, headers=exc.headers)


# authentication

def current_customer(creds: Optional[HTTPAuthorizationCredentials] = Depends(bearer)) -> Optional[int]:
    """The logged-in customer's id

    Returns None only when AUTH_REQUIRED=false and no token was sent
    """
    if creds is None:
        if auth_required():
            raise HTTPException(401, "authentication required", headers={"WWW-Authenticate": "Bearer"})
        return None
    try:
        return decode_token(creds.credentials)
    except (jwt.PyJWTError, ValueError):
        raise HTTPException(401, "invalid or expired token", headers={"WWW-Authenticate": "Bearer"})


def require_owner(me: Optional[int], customer_id: int) -> None:
    if me is not None and me != customer_id:
        raise HTTPException(403, "you can only access your own data")


# request models

class LoginIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def clean_email(cls, v: str) -> str:
        return v.strip().lower()


class TransferIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    customerId: StrictInt = Field(gt=0)
    recipientId: StrictInt = Field(gt=0)
    amount: Decimal

    @field_validator("amount", mode="before")
    @classmethod
    def reject_bool(cls, v):
        if isinstance(v, bool):
            raise ValueError("amount must be a number")
        return v

    @field_validator("amount")
    @classmethod
    def check_amount(cls, v: Decimal) -> Decimal:
        if not v.is_finite():
            raise ValueError("amount must be a finite number")
        if v.as_tuple().exponent < -2:
            raise ValueError("amount must have at most 2 decimal places")
        if v < MIN_AMOUNT or v > MAX_AMOUNT:
            raise ValueError("amount must be between 10 and 1000")
        return v


# endpoints

@app.get("/", include_in_schema=False)
def web_page():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health")
def health():
    try:
        with psycopg.connect(conninfo()) as conn:
            conn.execute("SELECT 1")
    except psycopg.Error:
        return JSONResponse(status_code=503, content={"status": "error", "detail": "database unreachable"})
    return {"status": "ok"}


@app.post("/auth/login")
def login(body: LoginIn, conn=Depends(get_conn)):
    row = conn.execute(
        "SELECT id, full_name, email, password_hash FROM customers WHERE email = %s", (body.email,)
    ).fetchone()
    # Always run one hash check, so an unknown email takes as long as a wrong password.
    password_ok = verify_password(body.password, row["password_hash"] if row else dummy_hash())
    if row is None or not password_ok:
        return error(401, "invalid email or password")
    return {
        "accessToken": create_token(row["id"]),
        "tokenType": "bearer",
        "expiresInSeconds": token_minutes() * 60,
        "customer": {"id": row["id"], "fullName": row["full_name"], "email": row["email"]},
    }


@app.get("/me")
def me(customer_id: Optional[int] = Depends(current_customer), conn=Depends(get_conn)):
    if customer_id is None:
        raise HTTPException(401, "authentication required", headers={"WWW-Authenticate": "Bearer"})
    row = conn.execute("SELECT id, full_name, email FROM customers WHERE id = %s", (customer_id,)).fetchone()
    if row is None:
        raise HTTPException(401, "invalid or expired token", headers={"WWW-Authenticate": "Bearer"})
    return {"id": row["id"], "fullName": row["full_name"], "email": row["email"]}


@app.post("/transfers", status_code=201)
def create_transfer(body: TransferIn, me: Optional[int] = Depends(current_customer), conn=Depends(get_conn)):
    require_owner(me, body.customerId)

    customer = conn.execute("SELECT 1 FROM customers WHERE id = %s", (body.customerId,)).fetchone()
    if customer is None:
        return error(400, f"customer {body.customerId} does not exist")

    recipient = conn.execute(
        "SELECT 1 FROM recipients WHERE id = %s AND customer_id = %s",
        (body.recipientId, body.customerId),
    ).fetchone()
    if recipient is None:
        return error(400, f"recipient {body.recipientId} does not belong to customer {body.customerId}")

    fee = calculate_fee(body.amount)
    total = body.amount + fee
    row = conn.execute(
        """INSERT INTO transfers (customer_id, recipient_id, amount, fee, total, status)
           VALUES (%s, %s, %s, %s, %s, 'PENDING') RETURNING *""",
        (body.customerId, body.recipientId, body.amount, fee, total),
    ).fetchone()
    conn.commit()
    return serialize(row)


@app.get("/transfers/{transfer_id}")
def get_transfer(transfer_id: int, me: Optional[int] = Depends(current_customer), conn=Depends(get_conn)):
    row = conn.execute("SELECT * FROM transfers WHERE id = %s", (transfer_id,)).fetchone()
    # Someone else's transfer looks the same as a missing one, so ids cannot be probed.
    if row is None or (me is not None and row["customer_id"] != me):
        return error(404, f"transfer {transfer_id} not found")
    return serialize(row)


@app.patch("/transfers/{transfer_id}/cancel")
def cancel_transfer(transfer_id: int, me: Optional[int] = Depends(current_customer), conn=Depends(get_conn)):
    # Single atomic UPDATE: two concurrent cancels cannot both succeed.
    row = conn.execute(
        """UPDATE transfers SET status = 'CANCELLED'
           WHERE id = %s AND status = 'PENDING' AND (%s::bigint IS NULL OR customer_id = %s::bigint)
           RETURNING *""",
        (transfer_id, me, me),
    ).fetchone()
    conn.commit()
    if row is not None:
        return serialize(row)

    current = conn.execute("SELECT status, customer_id FROM transfers WHERE id = %s", (transfer_id,)).fetchone()
    if current is None or (me is not None and current["customer_id"] != me):
        return error(404, f"transfer {transfer_id} not found")
    return error(409, f"only PENDING transfers can be cancelled; this one is {current['status']}")


@app.get("/customers/{customer_id}/transfers")
def list_customer_transfers(
    customer_id: int,
    status: Optional[str] = None,
    me: Optional[int] = Depends(current_customer),
    conn=Depends(get_conn),
):
    require_owner(me, customer_id)
    if status is not None:
        status = status.upper()
        if status not in STATUSES:
            return error(400, f"status must be one of {', '.join(sorted(STATUSES))}")

    if conn.execute("SELECT 1 FROM customers WHERE id = %s", (customer_id,)).fetchone() is None:
        return error(404, f"customer {customer_id} not found")

    sql = "SELECT * FROM transfers WHERE customer_id = %s"
    params: list = [customer_id]
    if status:
        sql += " AND status = %s"
        params.append(status)
    sql += " ORDER BY created_at DESC, id DESC"
    return [serialize(r) for r in conn.execute(sql, params).fetchall()]


@app.get("/customers/{customer_id}/recipients")
def list_customer_recipients(customer_id: int, me: Optional[int] = Depends(current_customer), conn=Depends(get_conn)):
    require_owner(me, customer_id)
    if conn.execute("SELECT 1 FROM customers WHERE id = %s", (customer_id,)).fetchone() is None:
        return error(404, f"customer {customer_id} not found")
    rows = conn.execute(
        "SELECT id, full_name, country FROM recipients WHERE customer_id = %s ORDER BY full_name",
        (customer_id,),
    ).fetchall()
    return [{"id": r["id"], "fullName": r["full_name"], "country": r["country"]} for r in rows]
