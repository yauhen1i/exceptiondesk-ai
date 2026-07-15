import time
from collections import defaultdict, deque
from threading import Lock
from uuid import uuid4

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint


class SecurityMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, rate_limit: int, max_request_bytes: int):
        super().__init__(app)
        self.rate_limit = rate_limit
        self.max_request_bytes = max_request_bytes
        self.requests: dict[str, deque[float]] = defaultdict(deque)
        self.lock = Lock()

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint):
        request_id = request.headers.get("X-Request-ID", str(uuid4()))[:80]
        content_length = request.headers.get("content-length")
        if content_length and int(content_length) > self.max_request_bytes:
            return JSONResponse(
                status_code=413,
                content={"detail": "Request body exceeds the configured limit"},
                headers={"X-Request-ID": request_id},
            )

        if request.url.path not in {"/health", "/metrics"}:
            client = request.client.host if request.client else "unknown"
            now = time.monotonic()
            with self.lock:
                timestamps = self.requests[client]
                while timestamps and now - timestamps[0] > 60:
                    timestamps.popleft()
                if len(timestamps) >= self.rate_limit:
                    return JSONResponse(
                        status_code=429,
                        content={"detail": "Rate limit exceeded"},
                        headers={"Retry-After": "60", "X-Request-ID": request_id},
                    )
                timestamps.append(now)

        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
        return response
