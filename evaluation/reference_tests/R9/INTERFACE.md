# R9 · Rate limiter

File: `rate_limiter.py` in the project root.

`class RateLimiter`:

- `RateLimiter(max_calls: int, clock=time.monotonic)`: `clock` is a function that returns the current time
  in seconds; tests pass their own clock. `ValueError` when `max_calls` is less than 1.
- `allow(user_id: str) -> bool`: `True` when the call is allowed, `False` when it is refused.

Rule: a call at time `t` is allowed when fewer than `max_calls` calls of the same user were allowed in the
last 60 seconds, that is in the window `(t − 60, t]`. Refused calls do not count. Users are counted separately.
