# Offline FastAPI AI Backend

A beginner-friendly FastAPI question-answering service with an offline mock
provider. It runs without API keys or network access.

## Endpoints

- `GET /health` returns `{"status": "ok"}`.
- `POST /ask` accepts `{"question": "What is FastAPI?"}` and returns an answer,
  sources, model name, and usage information.

The request is validated by Pydantic. Empty or whitespace-only questions and
questions longer than `MAX_QUESTION_CHARS` are rejected with HTTP 422.

## Run

```powershell
python -m uvicorn app.main:app --reload
```

The app is available at `http://127.0.0.1:8000`. Open
`http://127.0.0.1:8000/docs` for interactive API documentation.

## Test

```powershell
python -m pytest -v
```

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
