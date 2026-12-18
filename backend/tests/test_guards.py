from app.api.guards import RateLimiter


def test_rate_limiter_sliding_windows():
    now = [0.0]
    rl = RateLimiter([(2, 60), (3, 3600)], clock=lambda: now[0])
    assert rl.check("a") is None and rl.check("a") is None
    assert 1 <= rl.check("a") <= 61          # third in a minute: wait
    assert rl.check("b") is None             # other clients unaffected
    now[0] = 61
    assert rl.check("a") is None             # minute window has moved on
    now[0] = 130
    assert rl.check("a") > 60                # but the hourly limit (3) is now reached


def test_zero_disables_a_limit():
    rl = RateLimiter([(0, 60)])
    assert all(rl.check("a") is None for _ in range(100))
