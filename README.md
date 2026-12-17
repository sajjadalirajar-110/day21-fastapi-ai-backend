# Offline FastAPI AI Backend

A beginner-friendly FastAPI question-answering service with an offline mock
provider. It runs without API keys or network access.

## Endpoints

- `GET /health` returns `{"status": "ok"}`.
- `POST /auth/token` accepts `{"username": "...", "password": "..."}` and
  returns a JWT bearer token.
- `POST /ask` accepts `{"question": "What is FastAPI?"}` and returns an answer,
  sources, model name, and usage information. It requires authentication.
- `GET /history?limit=10` returns the most recent Q&A records, newest first.
  `limit` accepts values from 1 through 100. Normal users see only their own
  records; admins can see all records.
- `GET /admin/stats` returns total QA records and per-user counts. It requires
  the `admin` role.

The request is validated by Pydantic. Empty or whitespace-only questions and
questions longer than `MAX_QUESTION_CHARS` are rejected with HTTP 422.

## Run

```powershell
python -m uvicorn app.main:app --reload
```

The app is available at `http://127.0.0.1:8000`. Open
`http://127.0.0.1:8000/docs` for interactive API documentation.

## Docker

Build and run the API with Docker:

```powershell
docker build -t day21-fastapi-ai-backend .
docker run --rm -p 8000:8000 `
  -e AUTH_SECRET_KEY="<long-random-production-secret>" `
  -e DATABASE_URL="sqlite:///./data/app.db" `
  -v day21-data:/app/data `
  day21-fastapi-ai-backend
```

For a minimal local container setup, Docker Compose uses the same SQLite path
and a named volume:

```powershell
docker compose up --build
```

Set `AUTH_SECRET_KEY` in the shell before Compose to override the development
placeholder:

```powershell
$env:AUTH_SECRET_KEY="<long-random-development-secret>"
docker compose up --build
```

## Database

The app uses SQLite and SQLAlchemy. Tables are created automatically on
startup. The default database is `data/app.db`; the `data/` directory is
created automatically and ignored by Git.

Set `DATABASE_URL` in `.env` to use another SQLite database:

```text
DATABASE_URL=sqlite:///./data/app.db
```

## Authentication and roles

The app uses PBKDF2-HMAC-SHA256 with a unique salt for passwords and signed
HS256 JWTs for bearer authentication. The supported roles are `user` and
`admin`.

Authentication verifies identity. Authorization checks role permissions:
`get_current_user` authenticates every protected route, while
`require_role("admin")` authorizes the admin-only stats endpoint. FastAPI
dependencies keep authentication and authorization out of route-handler
business logic.

Use the token returned by `/auth/token` as a bearer header:

```text
Authorization: Bearer <access-token>
```

Create users with the safe seed script. It reads credentials from environment
variables and never stores a real password in source code:

```powershell
$env:SEED_USERNAME="dev-admin"
$env:SEED_PASSWORD="<choose-a-strong-password>"
$env:SEED_ROLE="admin"
python -m app.seed_users

$env:SEED_USERNAME="dev-user"
$env:SEED_PASSWORD="<choose-a-different-password>"
$env:SEED_ROLE="user"
python -m app.seed_users
```

The script uses `DATABASE_URL` from `.env` or the default database. Re-running
it for the same username updates that user's password hash and role.

## Test

```powershell
python -m ruff check .
python -m pytest -v
python -m app.evaluation
```

The tests use a temporary SQLite database and do not modify `data/app.db`.

## Observability & Evaluation

Every HTTP request receives a UUID request ID. The response includes it in the
`X-Request-ID` header, and error response bodies include the same ID in their
`request_id` field. This correlation ID makes it possible to connect a client
error, application log, and downstream trace without guessing which request
failed.

The request middleware logs one structured line containing the method, path,
status code, duration in milliseconds, and request ID. It never logs
Authorization headers, passwords, tokens, or full question/answer content.
Only safe metadata, such as a question length when available, may be added.
Logging failures are isolated so that observability does not turn a valid
request into a failed one.

Run the deterministic offline QA evaluation with:

```powershell
python -m app.evaluation
```

The evaluator uses `OfflineQAProvider` and the bundled sample questions; it
does not require a network connection or API key. It reports the number of
source-document keyword matches and the pass rate.

## Offline behavior

`OfflineQAProvider` returns deterministic answers for these sample questions:

- `What is FastAPI?`
- `What is RAG?`
- `What is an LLM?`

Other valid questions receive a safe offline fallback. No external provider or
secret is required. The `QAProvider` protocol defines the provider interface,
so a real provider can replace the offline implementation later.

## Configuration

Copy `.env.example` to `.env` when you want to override defaults:

- `APP_ENV=development`
- `MAX_QUESTION_CHARS=1000`
- `API_TIMEOUT_SECONDS=30`
- `DATABASE_URL=sqlite:///./data/app.db`
- `AUTH_SECRET_KEY=change-this-dev-secret-in-production`
- `AUTH_TOKEN_EXPIRE_MINUTES=60`

`AUTH_SECRET_KEY` is the JWT signing secret. The app logs a warning when the
development default is used. Set a long, random secret in production and keep
it out of source control. Use HTTPS, rotate secrets when needed, and never log
tokens or passwords.

## CI

The GitHub Actions workflow runs on pushes and pull requests targeting `main`.
It uses Ubuntu and Python 3.12 to install `requirements.txt`, run Ruff, run
the full pytest suite, and execute the deterministic offline evaluation.

## Production Notes & Limitations

- The default authentication secret is for development only. Production
  deployments must inject a long, random `AUTH_SECRET_KEY` through a secret
  manager and rotate it deliberately.
- SQLite is suitable for local development and small single-instance
  deployments. It is not a replacement for a managed database when multiple
  instances, concurrent writes, replicas, backups, or high availability are
  required.
- Production should use a managed database and secret manager, apply HTTPS and
  network controls, and add operational monitoring, backups, and restore
  procedures.
