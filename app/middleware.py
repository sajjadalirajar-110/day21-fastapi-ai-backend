import logging
from time import perf_counter
from typing import Any
from uuid import uuid4

from starlette.types import ASGIApp, Receive, Scope, Send

logger = logging.getLogger("app")


class RequestObservabilityMiddleware:
    """Add request IDs and emit safe structured request logs."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = str(uuid4())
        scope.setdefault("state", {})["request_id"] = request_id
        started_at = perf_counter()
        status_code = 500

        async def send_with_request_id(message: Any) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message["status"]
                headers = [
                    (name, value)
                    for name, value in message["headers"]
                    if name.lower() != b"x-request-id"
                ]
                headers.append((b"x-request-id", request_id.encode("ascii")))
                message["headers"] = headers
            await send(message)

        try:
            await self.app(scope, receive, send_with_request_id)
        finally:
            duration_ms = (perf_counter() - started_at) * 1000
            try:
                logger.info(
                    "request method=%s path=%s status_code=%s "
                    "duration_ms=%.3f request_id=%s",
                    scope["method"],
                    scope["path"],
                    status_code,
                    duration_ms,
                    request_id,
                )
            except Exception:
                # Logging must never turn a valid request into a failed request.
                pass
