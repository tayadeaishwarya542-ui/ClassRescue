import time
from collections import defaultdict, deque
from threading import Lock
from fastapi import HTTPException, Request, status

from app.security import get_client_ip


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window rate limiter per client IP + bucket."""

    def __init__(self):
        self._lock = Lock()
        self._buckets: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, limit: int, window_seconds: int = 60) -> None:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            q = self._buckets[key]
            while q and q[0] <= cutoff:
                q.popleft()
            if len(q) >= limit:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many requests. Please wait a moment and try again.",
                )
            q.append(now)


rate_limiter = SlidingWindowRateLimiter()


def limit_requests(bucket: str, limit: int, window_seconds: int = 60):
    def _dep(request: Request):
        ip = get_client_ip(request)
        rate_limiter.check(f"{bucket}:{ip}", limit=limit, window_seconds=window_seconds)
    return _dep

