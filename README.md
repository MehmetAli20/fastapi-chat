# fastapi-chat

A small FastAPI service with a `/chat` endpoint that calls Claude (Anthropic API) and returns Pydantic-validated JSON.

Built to practice FastAPI fundamentals: request and response models, validation, dependency injection, settings, error handling, testing and Docker.

## Stack

- Python 3.14, [uv](https://docs.astral.sh/uv/)
- FastAPI, Pydantic, pydantic-settings
- Anthropic Python SDK (async client)
- pytest, Docker

## Setup

Create a `.env` file in the project root:

```
LLM_API_KEY=sk-ant-...
LLM_MODEL=claude-haiku-5-5
```

`LLM_MODEL` is optional. Then run:

```
uv sync
uv run fastapi dev main.py
```

Open http://127.0.0.1:8000/docs.

## API

`POST /chat`

```json
{
  "messages": [{"role": "user", "content": "What is FastAPI?"}],
  "max_tokens": 1024
}
```

```json
{
  "reply": "FastAPI is a modern Python web framework for building APIs.",
  "model": "claude-haiku-5-5",
  "message_count": 1,
  "created_at": "2026-11-28T12:00:00Z",
  "finish_reason": "complete",
  "input_tokens": 25,
  "output_tokens": 14
}
```

- `role` is `user` or `assistant`, and the first message must be `user`. Anything else returns 422.
- The system prompt lives on the server. Clients cannot send `system` messages.
- `finish_reason` is `complete`, `truncated`, `refused` or `other`.

## Error mapping

| Provider error | HTTP status |
|---|---|
| Timeout | 504 |
| Rate limit, overload, 5xx, connection error | 503 + `Retry-After` |
| Invalid key, model not found, permission, billing | 500 |
| Anything else | 502 |

## Tests

```
uv run pytest -v
```

Tests replace the LLM with a fake through `dependency_overrides`: no API key, no network, no cost.

## Docker

```
docker build -t fastapi-chat .
docker run --rm -p 8000:8000 --env-file .env fastapi-chat
```

The image never contains `.env`; the key is passed at runtime. Without it, the app fails fast at startup.