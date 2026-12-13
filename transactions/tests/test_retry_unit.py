from psycopg2 import errors

from transactions.retry import run_transaction, stats


def test_retries_then_succeeds():
    calls = {"n": 0}

    def flaky(cur):
        calls["n"] += 1
        if calls["n"] < 3:
            raise errors.SerializationFailure("simulated conflict")
        cur.execute("SELECT 1")
        return "ok"

    before = stats["retries"]
    assert run_transaction(flaky) == "ok"
    assert calls["n"] == 3                      # failed twice, worked on 3rd try
    assert stats["retries"] == before + 2


def test_business_error_is_not_retried():
    from transactions.errors import SeatUnavailable
    calls = {"n": 0}

    def always_unavailable(cur):
        calls["n"] += 1
        raise SeatUnavailable()

    try:
        run_transaction(always_unavailable)
        assert False, "should have raised"
    except SeatUnavailable:
        pass
    assert calls["n"] == 1                      # no retry for business errors