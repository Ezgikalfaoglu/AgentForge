import pytest

from rate_limiter import RateLimiter


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


@pytest.fixture
def clock():
    return Clock()


def test_allows_up_to_n_calls(clock):
    rl = RateLimiter(3, clock=clock)
    assert [rl.allow("u") for _ in range(3)] == [True, True, True]


def test_refuses_call_over_the_limit(clock):
    rl = RateLimiter(2, clock=clock)
    rl.allow("u"); rl.allow("u")
    assert rl.allow("u") is False


def test_users_are_counted_separately(clock):
    rl = RateLimiter(1, clock=clock)
    assert rl.allow("a") is True
    assert rl.allow("b") is True
    assert rl.allow("a") is False


def test_window_opens_again_after_60_seconds(clock):
    rl = RateLimiter(1, clock=clock)
    rl.allow("u")
    clock.now += 59.9
    assert rl.allow("u") is False
    clock.now += 0.1  # exactly 60 s after the first call: it has left the window
    assert rl.allow("u") is True


def test_window_slides(clock):
    rl = RateLimiter(2, clock=clock)
    rl.allow("u")          # t = 1000
    clock.now += 30
    rl.allow("u")          # t = 1030
    clock.now += 31        # t = 1061: the call at 1000 left the window, the one at 1030 did not
    assert rl.allow("u") is True
    assert rl.allow("u") is False


def test_refused_calls_do_not_count(clock):
    rl = RateLimiter(1, clock=clock)
    rl.allow("u")
    for _ in range(5):
        clock.now += 10
        rl.allow("u")      # refused, must not push the window
    clock.now = 1060.0
    assert rl.allow("u") is True


@pytest.mark.parametrize("bad", [0, -1])
def test_max_calls_below_one_is_refused(bad):
    with pytest.raises(ValueError):
        RateLimiter(bad)


def test_default_clock_works():
    rl = RateLimiter(1)
    assert rl.allow("u") is True and rl.allow("u") is False
