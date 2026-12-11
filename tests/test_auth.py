import pytest

from app.security import create_token, hash_password, verify_password

PASSWORD = "Wiremit#2026"  # demo password used by seed.sql


@pytest.fixture(autouse=True)
def auth_on(monkeypatch):
    monkeypatch.setenv("AUTH_REQUIRED", "true")


def login(client, email="tendai.moyo@example.com", password=PASSWORD):
    return client.post("/auth/login", json={"email": email, "password": password})


def headers(client, email="tendai.moyo@example.com"):
    return {"Authorization": "Bearer " + login(client, email).json()["accessToken"]}


# password hashing

def test_password_hash_roundtrip_and_salting():
    a, b = hash_password("secret"), hash_password("secret")
    assert a != b
    assert verify_password("secret", a)
    assert not verify_password("Secret", a)
    assert not verify_password("secret", "garbage")


# login

def test_login_success(client):
    r = login(client)
    assert r.status_code == 200
    body = r.json()
    assert body["tokenType"] == "bearer"
    assert body["accessToken"]
    assert body["customer"]["id"] == 1
    assert "password" not in str(body).lower()


def test_login_email_is_case_insensitive(client):
    assert login(client, email="  TENDAI.MOYO@example.com ").status_code == 200


def test_login_wrong_password_and_unknown_email_look_the_same(client):
    wrong = login(client, password="nope")
    unknown = login(client, email="nobody@example.com")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_login_rejects_bad_input(client):
    assert client.post("/auth/login", json={"email": "a@b.co"}).status_code == 400
    assert client.post("/auth/login", json={"email": "a@b.co", "password": "x" * 500}).status_code == 400


# protected endpoints

def test_health_and_web_page_stay_public(client):
    assert client.get("/health").status_code == 200
    assert client.get("/").status_code == 200


@pytest.mark.parametrize(
    "method, path",
    [("get", "/me"), ("get", "/transfers/1"), ("patch", "/transfers/2/cancel"),
     ("get", "/customers/1/transfers"), ("get", "/customers/1/recipients")],
)
def test_endpoints_require_a_token(client, method, path):
    r = getattr(client, method)(path)
    assert r.status_code == 401
    assert r.headers["www-authenticate"] == "Bearer"


def test_create_transfer_requires_a_token(client):
    r = client.post("/transfers", json={"customerId": 1, "recipientId": 1, "amount": 100})
    assert r.status_code == 401


def test_bad_tokens_are_rejected(client):
    for token in ["garbage", create_token(1, minutes=-5)]:
        assert client.get("/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_token_signed_with_another_secret_is_rejected(client, monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "a-completely-different-secret-0123456789abc")
    forged = create_token(1)
    monkeypatch.setenv("JWT_SECRET", "test-secret-only-for-the-test-suite-0123456789")
    assert client.get("/me", headers={"Authorization": f"Bearer {forged}"}).status_code == 401


def test_me(client):
    r = client.get("/me", headers=headers(client))
    assert r.status_code == 200
    assert r.json()["fullName"] == "Tendai Moyo"


# customers can only reach their own data

def test_create_transfer_for_self(client):
    r = client.post("/transfers", headers=headers(client),
                    json={"customerId": 1, "recipientId": 1, "amount": 100})
    assert r.status_code == 201
    assert r.json()["total"] == "103.00"


def test_cannot_create_transfer_as_another_customer(client):
    r = client.post("/transfers", headers=headers(client),
                    json={"customerId": 2, "recipientId": 3, "amount": 100})
    assert r.status_code == 403


def test_own_transfer_visible_other_hidden(client):
    h = headers(client)
    assert client.get("/transfers/1", headers=h).status_code == 200
    assert client.get("/transfers/4", headers=h).status_code == 404   # belongs to customer 2


def test_cannot_cancel_someone_elses_transfer(client):
    h = headers(client)
    r = client.patch("/transfers/4/cancel", headers=h)
    assert r.status_code == 404
    # and it is untouched
    other = headers(client, "rudo.ncube@example.com")
    assert client.get("/transfers/4", headers=other).json()["status"] == "PAID"


def test_cancel_own_pending_transfer(client):
    h = headers(client)
    assert client.patch("/transfers/2/cancel", headers=h).json()["status"] == "CANCELLED"
    assert client.patch("/transfers/2/cancel", headers=h).status_code == 409


def test_list_and_recipients_are_scoped(client):
    h = headers(client)
    assert client.get("/customers/1/transfers", headers=h).status_code == 200
    assert client.get("/customers/1/recipients", headers=h).status_code == 200
    assert client.get("/customers/2/transfers", headers=h).status_code == 403
    assert client.get("/customers/2/recipients", headers=h).status_code == 403
