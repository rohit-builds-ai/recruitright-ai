"""Authentication, rate limiting and request-size guard."""

from __future__ import annotations

import hmac
import threading
import time
from collections import defaultdict, deque

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import Settings, get_settings

_bearer = HTTPBearer(auto_error=False)


def require_auth(
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    settings: Settings = Depends(get_settings),
) -> str:
    """Returns the actor name. Demo/test mode without API_TOKEN is open (localhost demo)."""
    if not settings.auth_required:
        return "demo-recruiter"
    token = settings.api_token.get_secret_value() if settings.api_token else ""
    if not token or creds is None or not hmac.compare_digest(creds.credentials.encode(), token.encode()):
        raise HTTPException(
            status_code=401, detail="Missing or invalid bearer token", headers={"WWW-Authenticate": "Bearer"}
        )
    return "recruiter"


class RateLimiter:
    """Fixed-window-ish sliding log per (bucket, client). In-process; fine for a single instance."""

    def __init__(self) -> None:
        self._hits: dict[tuple[str, str], deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, bucket: str, client: str, limit: int, window_s: float = 60.0) -> None:
        now = time.monotonic()
        with self._lock:
            q = self._hits[(bucket, client)]
            while q and now - q[0] > window_s:
                q.popleft()
            if len(q) >= limit:
                raise HTTPException(status_code=429, detail=f"Rate limit exceeded for {bucket}; try again shortly.")
            q.append(now)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


limiter = RateLimiter()


def client_key(request: Request) -> str:
    return request.client.host if request.client else "unknown"
