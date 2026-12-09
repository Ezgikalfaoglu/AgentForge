import time
from collections import defaultdict, deque


class RateLimiter:
    def __init__(self, max_calls, clock=time.monotonic):
        if max_calls < 1:
            raise ValueError("max_calls must be at least 1")
        self.max_calls = max_calls
        self.clock = clock
        self._calls = defaultdict(deque)

    def allow(self, user_id):
        now = self.clock()
        q = self._calls[user_id]
        while q and q[0] <= now - 60:
            q.popleft()
        if len(q) < self.max_calls:
            q.append(now)
            return True
        return False
