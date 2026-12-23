from collections import deque
from collections.abc import Callable
from threading import Lock
import time


class RateLimiter:
    """Allows each visitor a number of requests within a period of time.

    The times of recent requests are kept in memory only.
    """

    def __init__(
        self,
        limit: int,
        window_seconds: float,
        clock: Callable[[], float] = time.monotonic,
    ):
        self.limit = limit
        self.window_seconds = window_seconds
        self.clock = clock
        self.requests: dict[str, deque[float]] = {}
        self.lock = Lock()

    def allow(self, visitor: str) -> bool:
        now = self.clock()

        with self.lock:
            self.forget_old_requests(now)
            times = self.requests.setdefault(visitor, deque())

            if len(times) >= self.limit:
                return False

            times.append(now)
            return True

    def forget_old_requests(self, now: float) -> None:
        for visitor, times in list(self.requests.items()):
            while times and times[0] <= now - self.window_seconds:
                times.popleft()

            if not times:
                del self.requests[visitor]
