# Wiremit transfers service

First version of a transfers service. Customers send money in USD to recipients they have saved. The fee is 3% of the amount with a minimum of USD 2.00, the customer pays amount + fee, and amounts must be between USD 10 and USD 1,000.

Built with Python 3.14, FastAPI, PostgreSQL 16, Docker Compose and GitHub Actions.

## Where I focused and why

I focused on the backend and the data layer. In a payments service the most important thing is that the money is right, so I put my time into making the rules hard to break: the schema enforces the amount limits, a minimum fee, total = amount + fee, the allowed statuses, and that a recipient belongs to the customer sending to them. Amounts are exact decimals (never floats), and the API tests run against a real PostgreSQL database, not a mock. I did not build a web page or mobile screen.

## Start the service

You need Docker with Compose.

```
git clone https://github.com/Wyt2702/wiremit-transfers.git
cd wiremit-transfers
cp .env.example .env
docker compose up --build --wait
```

The API is then at http://localhost:8000 (interactive docs at http://localhost:8000/docs). The first start creates the tables and loads the sample data from `schema.sql` and `seed.sql`. To wipe the data and start again, run `docker compose down -v`.

Database settings come from environment variables (see `.env.example`). The password in `.env.example` is a placeholder; `.env` itself is not committed.

Try it:

```
curl localhost:8000/health
curl -X POST localhost:8000/transfers -H "Content-Type: application/json" \
  -d '{"customerId":1,"recipientId":1,"amount":75.50}'
curl -X POST localhost:8000/transfers -H "Content-Type: application/json" \
  -d '{"customerId":1,"recipientId":1,"amount":5}'
curl -X PATCH localhost:8000/transfers/12/cancel
curl "localhost:8000/customers/1/transfers?status=PENDING"
```

## Run the tests

The tests use a real PostgreSQL database. Start only the database, then run pytest:

```
docker compose up -d --wait db
python -m venv .venv
source .venv/bin/activate          # Windows Git Bash: source .venv/Scripts/activate
pip install -r requirements-dev.txt
set -a; source .env; set +a
pytest -q
```

Warning: the API tests reload `schema.sql` and `seed.sql`, which drops and recreates the tables, so only point them at a throwaway database.

GitHub Actions (`.github/workflows/ci.yml`) runs the tests against a PostgreSQL service on every push. A second job builds the Docker stack from a fresh checkout and sends real requests to it.

## Endpoints

| Endpoint | Behaviour |
|---|---|
| `GET /health` | `{"status": "ok"}`, or 503 if the database cannot be reached |
| `POST /transfers` | Body: `customerId`, `recipientId`, `amount`. Validates, calculates fee and total, saves as PENDING, returns 201. Invalid input returns 400 with a message |
| `GET /transfers/{id}` | One transfer, or 404 |
| `PATCH /transfers/{id}/cancel` | Cancels a PENDING transfer. 409 if it is not PENDING, 404 if it does not exist |
| `GET /customers/{id}/transfers` | A customer's transfers, newest first. Optional `?status=` filter |

## Reporting queries

`queries.sql` holds the three queries (pending for over an hour, totals per customer this month, customers who never sent a transfer). With the stack running:

```
docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < queries.sql
```

## Design decisions

- **Exact money.** `NUMERIC(12,2)` in the database and `Decimal` in Python. The fee is 3% rounded half up to the cent, minimum 2.00. The original function used 0.3 instead of 0.03, compared (`==`) where it meant to assign, rounded to whole dollars, and used floats.
- **Fee and total are stored on each transfer**, so a future fee change does not rewrite history. A CHECK constraint keeps `total = amount + fee`.
- **A recipient must belong to the sending customer**, enforced by the database with a composite foreign key `(recipient_id, customer_id)`, not only by the API.
- **Cancelling is one atomic UPDATE** that only matches PENDING rows, so two requests cannot both succeed.
- **All SQL uses parameters**, so user input is never pasted into a query.
- **Validation errors return 400**, as the brief asks (FastAPI's default is 422).
- **The API container has a healthcheck**, so `docker compose up --wait` returns only when the service really answers.

## Assumptions

- Amounts are inclusive of 10 and 1,000 and may have at most 2 decimal places; anything else is a 400.
- On `POST /transfers`, an unknown customer, or a recipient that is not that customer's, is a 400 (invalid input). `GET /customers/{id}/transfers` for an unknown customer is a 404.
- Query (b) counts PAID transfers only, decides "this month" by `created_at`, and uses the calendar month in the database session time zone (UTC in Docker).
- There are no endpoints to move a transfer to PAID or FAILED, because the brief does not ask for them. The sample data contains those statuses.
- No authentication, as this is a first version.
- `schema.sql` starts with `DROP TABLE IF EXISTS` so it can be re-run in development. That would not be acceptable in production.
- The sample data uses fictional people and `example.com` emails.

## What I would do next

- Add an idempotency key to `POST /transfers` so a retried request cannot create a duplicate.
- Add an endpoint and a simple state machine for moving transfers to PAID or FAILED.
- Use database migrations (for example Alembic) instead of a single schema file.
- Authentication, and pagination on the list endpoint.
- Make customer emails unique ignoring case.
- Make the sample-data timestamps safe in the first hours of a month (a few rows are `now() - 3 hours`, which falls into the previous month if loaded just after midnight on the 1st).
- A small web page that creates and lists transfers using the API.
