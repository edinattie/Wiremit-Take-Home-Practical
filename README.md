# Wiremit Transfers Service

It is a small transfers service. A customer logs in, picks a saved recipient and sends money in USD. Wiremit charges 3% of the amount with a minimum fee of USD 2.00, and the customer pays the amount plus the fee. Amounts must be between USD 10 and USD 1,000.

Built with Python (FastAPI), PostgreSQL and Docker, plus a simple web page.

## Where I focused and why

I focused on backend and data. SQL, data management and ensuring accuracy are areas where I am most comfortable. In practice, that meant:

- money is handled as exact decimals, never floats
- the database enforces the rules too, not just the API (CHECK constraints, and a foreign key that makes sure a recipient belongs to the customer sending to them)
- the tests run against a real PostgreSQL database

I also did the Docker and CI setup, and I built the web page option where I added login because a service that moves money should not let anyone see anyone else's transfers.

## Project structure

```
.
├── app/
│   ├── main.py
│   ├── fees.py
│   ├── security.py
│   ├── config.py
│   └── static/
│       └── index.html
├── tests/
│   ├── conftest.py
│   ├── test_fees.py
│   ├── test_api.py
│   └── test_auth.py
├── .github/workflows/
│   └── ci.yml
├── schema.sql
├── seed.sql
├── queries.sql
├── Dockerfile
├── docker-compose.yml
├── .env.example
├── requirements.txt
├── requirements-dev.txt
├── pytest.ini
└── README.md
```

## How to start it

You need Docker with Docker Compose.

```bash
cp .env.example .env
```

Open `.env` and set `POSTGRES_PASSWORD` and `JWT_SECRET` to your own values. This generates a good secret:

```bash
openssl rand -hex 32
```

Then:

```bash
docker compose up --build
```

When the log says Uvicorn is running:

- Web page: http://localhost:8000
- API docs: http://localhost:8000/docs
- Health check: http://localhost:8000/health

The database is created from `schema.sql` and `seed.sql` the first time it starts. To wipe everything and go back to the sample data:

```bash
docker compose down -v
docker compose up --build
```

## Logging in

The four sample customers all use the same demo password. They are made-up people and the password is only stored as a hash.

| Customer | Email |
|---|---|
| Tendai Moyo | tendai.moyo@example.com |
| Rudo Ncube | rudo.ncube@example.com |
| Farai Dube | farai.dube@example.com |
| Chipo Sibanda | chipo.sibanda@example.com (has no transfers) |

Using the API directly:

```bash
TOKEN=$(curl -s -X POST localhost:8000/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"tendai.moyo@example.com","password":"Wiremit#2026"}' \
  | python3 -c 'import sys,json; print(json.load(sys.stdin)["accessToken"])')

curl -X POST localhost:8000/transfers \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"customerId":1,"recipientId":1,"amount":100}'
```

The brief does not mention login, so I added a switch. If you set `AUTH_REQUIRED=false` in `.env` and restart, the API works exactly as the brief describes, with no token needed.

## Running the tests

The tests need the database running.

```bash
docker compose up -d db
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
set -a; source .env; set +a
pytest -v
```

The tests reload the tables before every test, so they use their own database called `<POSTGRES_DB>_test`, which is created automatically. The same tests run on every push through GitHub Actions.

## Looking at the database

It is plain PostgreSQL 16 running in a Docker container. Three ways to see the tables:

```bash
# 1. Command line (then try \dt  or  SELECT * FROM transfers;)
docker compose exec db psql -U wiremit wiremit

# 2. In the browser with Adminer, at http://localhost:8080
#    System: PostgreSQL, Server: db, then the user, password and database from .env
docker compose --profile tools up -d adminer

# 3. A desktop tool like DBeaver or pgAdmin: host localhost, port 5432
```

To run my three queries:

```bash
set -a; source .env; set +a
docker compose exec -T db psql -U "$POSTGRES_USER" "$POSTGRES_DB" < queries.sql
```

## Endpoints

| Endpoint | What it does |
|---|---|
| `GET /health` | Returns `{"status":"ok"}`, or 503 if the database cannot be reached |
| `POST /auth/login` | Email and password in, token out. 401 if the details are wrong |
| `GET /me` | The logged-in customer |
| `POST /transfers` | Creates a PENDING transfer and returns 201. Returns 400 with a clear message for bad input |
| `GET /transfers/{id}` | One transfer, or 404 |
| `PATCH /transfers/{id}/cancel` | Cancels a PENDING transfer. 409 if it is not PENDING |
| `GET /customers/{id}/transfers` | A customer's transfers, newest first. Optional `?status=` filter |
| `GET /customers/{id}/recipients` | A customer's saved recipients (the web page uses this) |

Everything except `/health`, `/auth/login` and the web page needs a token. A customer can only see and change their own data.

## The fee calculation (Task 2)

The original function had five problems:

1. The rate was `0.3` (30%) instead of `0.03` (3%).
2. `fee == 2` compares instead of assigning, so the USD 2.00 minimum never applied.
3. `round(fee)` rounds to whole dollars, but fees need cents.
4. It used floats for money, which can give small rounding errors.
5. It did no checking of the input.

My version in `app/fees.py` uses `Decimal`, rounds to the cent (half up), applies the minimum properly and rejects bad input. The tests cover the five cases from the brief and a few extra ones around the edges (for example 66.66 and 83.50).

## Assumptions I made

- Fees are rounded half up to the cent. For example 3% of 83.50 is 2.505, which becomes 2.51.
- Amounts can have at most 2 decimal places, and 10.00 and 1000.00 are both allowed.
- Money comes back in the JSON as strings like `"103.00"` so nothing gets rounded as a float.
- An unknown customer, or a recipient that belongs to someone else, returns 400 because the brief says invalid input is a 400.
- For query (b) I only count PENDING and PAID transfers, because FAILED and CANCELLED ones did not move any money.
- Cancelling is one `UPDATE ... WHERE status = 'PENDING'`, so two cancels at the same moment cannot both succeed.
- Reading or cancelling someone else's transfer gives 404, so people cannot guess ids. Using another customer's id in a URL gives 403.
- Wrong password and unknown email give the same message.
- The sample dates are relative to `now()`, so the queries always return rows.

## What I did not finish

- No mobile app.
- No sign-up, password reset or refresh tokens. The customers come from the sample data.
- No limit on repeated wrong passwords.

## What I would do next

- Limit failed logins and store the token in a cookie instead of the browser's sessionStorage.
- Add an idempotency key to `POST /transfers`, so a retry cannot create a duplicate transfer.
- Add database migrations and a connection pool instead of loading raw SQL files.
- Add pagination to the transfers list.
- Add a way for a transfer to move from PENDING to PAID or FAILED, and keep a history of status changes.
- Add logging, with a request id on every response.

## Author
Editor Natalia Chisango