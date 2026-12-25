import threading
import time
from typing import Dict, List

from fastapi import HTTPException, status


class RateLimiter:
    """Small in-memory sliding-window limiter.

    Counters live in this process, so they reset on deploy and are not shared
    between workers. Move this to the database or Redis before scaling out.
    """

    def __init__(self, max_hits: int, window_seconds: int, message: str):
        self.max_hits = max_hits
        self.window_seconds = window_seconds
        self.message = message
        self._hits: Dict[str, List[float]] = {}
        self._lock = threading.Lock()

    def _recent(self, key: str, now: float) -> List[float]:
        cutoff = now - self.window_seconds
        return [hit for hit in self._hits.get(key, []) if hit > cutoff]

    def _raise_if_limited(self, hits: List[float]) -> None:
        if len(hits) >= self.max_hits:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=self.message,
            )

    def _record(self, key: str, hits: List[float], now: float) -> None:
        self._hits[key] = hits + [now]

        # Forget idle keys so memory stays bounded.
        if len(self._hits) > 10_000:
            self._hits = {
                k: recent
                for k in list(self._hits)
                for recent in [self._recent(k, now)]
                if recent
            }

    def check(self, key: str) -> None:
        """Reject the request if the key is over its limit."""
        with self._lock:
            self._raise_if_limited(self._recent(key, time.monotonic()))

    def add(self, key: str) -> None:
        """Count one hit without rejecting."""
        with self._lock:
            now = time.monotonic()
            self._record(key, self._recent(key, now), now)

    def hit(self, key: str) -> None:
        """Check and count in one step."""
        with self._lock:
            now = time.monotonic()
            hits = self._recent(key, now)
            self._raise_if_limited(hits)
            self._record(key, hits, now)

    def clear(self, key: str) -> None:
        with self._lock:
            self._hits.pop(key, None)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


# Only failed logins are counted.
login_limiter = RateLimiter(
    max_hits=10,
    window_seconds=5 * 60,
    message="Too many failed login attempts. Please try again in a few minutes.",
)

email_code_minute_limiter = RateLimiter(
    max_hits=1,
    window_seconds=60,
    message="Please wait a minute before requesting another code.",
)

email_code_hour_limiter = RateLimiter(
    max_hits=5,
    window_seconds=60 * 60,
    message="Too many codes requested. Please try again later.",
)
