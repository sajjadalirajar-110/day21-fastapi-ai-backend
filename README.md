# Offline FastAPI AI Backend

A beginner-friendly FastAPI question-answering service with an offline mock
provider. It runs without API keys or network access.

## Endpoints

- `GET /health` returns `{"status": "ok"}`.
- `POST /ask` accepts `{"question": "What is FastAPI?"}` and returns an answer,
  sources, model name, and usage information.
- `GET /history?limit=10` returns the most recent Q&A records, newest first.
  `limit` accepts values from 1 through 100.

The request is validated by Pydantic. Empty or whitespace-only questions and
questions longer than `MAX_QUESTION_CHARS` are rejected with HTTP 422.

## Run

```powershell
python -m uvicorn app.main:app --reload
```

The app is available at `http://127.0.0.1:8000`. Open
`http://127.0.0.1:8000/docs` for interactive API documentation.

## Database

The app uses SQLite and SQLAlchemy. Tables are created automatically on
startup. The default database is `data/app.db`; the `data/` directory is
created automatically and ignored by Git.

Set `DATABASE_URL` in `.env` to use another SQLite database:

```text
DATABASE_URL=sqlite:///./data/app.db
```

## Test

```powershell
python -m pytest -v
```

The tests use a temporary SQLite database and do not modify `data/app.db`.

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

No secrets are needed by the offline implementation.
