"""The counter table must not grow forever, and cleanup must never break a request.

``prune_rate_limit_buckets()`` existed in migration 005 but nothing called it, so
every distinct subject kept a row for the life of the database. One background
task per process now prunes on an age threshold that is always longer than the
longest configured window, so an active counter can never be deleted early.
"""
import asyncio
from types import SimpleNamespace

import pytest

import server as backend_server


def _rpc_returning(value, recorder=None):
    def rpc(name, params):
        if recorder is not None:
            recorder.append((name, params))
        return SimpleNamespace(execute=lambda: SimpleNamespace(data=value))

    return rpc


# ---------------------------------------------------------------------------
# Retention
# ---------------------------------------------------------------------------
def test_retention_is_longer_than_every_configured_window():
    retention = backend_server._rate_limit_retention_seconds()

    longest = max(
        backend_server._rate_limit_config(scope, dimension)[1]
        for scope, dimensions in backend_server.DEFAULT_RATE_LIMITS.items()
        for dimension in dimensions
    )
    assert retention >= longest * 2
    assert retention >= 86400


def test_retention_follows_a_raised_window(monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_AI_DAILY_WINDOW_SECONDS", "200000")

    assert backend_server._rate_limit_retention_seconds() == 400000


# ---------------------------------------------------------------------------
# A single prune pass
# ---------------------------------------------------------------------------
def test_prune_calls_the_rpc_with_the_retention(monkeypatch):
    calls = []
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "1")
    monkeypatch.setattr(backend_server, "supabase", SimpleNamespace(rpc=_rpc_returning(7, calls)))

    assert backend_server.prune_rate_limit_buckets_once() == 7
    assert calls == [
        (
            "prune_rate_limit_buckets",
            {"p_older_than_seconds": backend_server._rate_limit_retention_seconds()},
        )
    ]


@pytest.mark.parametrize("payload", [3, [3], {"prune_rate_limit_buckets": 3}, {"count": 3}])
def test_prune_understands_the_usual_payload_shapes(monkeypatch, payload):
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "1")
    monkeypatch.setattr(backend_server, "supabase", SimpleNamespace(rpc=_rpc_returning(payload)))

    assert backend_server.prune_rate_limit_buckets_once() == 3


@pytest.mark.parametrize("payload", [None, "unexpected", {}, [None]])
def test_an_unexpected_payload_is_treated_as_zero(monkeypatch, payload):
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "1")
    monkeypatch.setattr(backend_server, "supabase", SimpleNamespace(rpc=_rpc_returning(payload)))

    assert backend_server.prune_rate_limit_buckets_once() == 0


def test_a_cleanup_failure_never_propagates(monkeypatch, caplog):
    def rpc(name, params):
        raise RuntimeError("permission denied for function prune_rate_limit_buckets")

    monkeypatch.setenv("RATE_LIMIT_ENABLED", "1")
    monkeypatch.setattr(backend_server, "supabase", SimpleNamespace(rpc=rpc))

    with caplog.at_level("WARNING"):
        assert backend_server.prune_rate_limit_buckets_once() == 0

    assert "Rate-limit cleanup failed" in caplog.text
    assert "permission denied" not in caplog.text  # type name only, no store details


def test_cleanup_is_skipped_when_the_limiter_is_off(monkeypatch):
    def rpc(name, params):  # pragma: no cover - must not be called
        raise AssertionError("the RPC must not run when the limiter is disabled")

    monkeypatch.setenv("RATE_LIMIT_ENABLED", "0")
    monkeypatch.setattr(backend_server, "supabase", SimpleNamespace(rpc=rpc))

    assert backend_server.prune_rate_limit_buckets_once() == 0


def test_cleanup_is_skipped_without_a_durable_store(monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "1")
    monkeypatch.setattr(backend_server, "supabase", SimpleNamespace())

    assert backend_server.prune_rate_limit_buckets_once() == 0


def test_repeated_passes_are_idempotent_like_several_instances(monkeypatch):
    """Two processes pruning the same window must both succeed harmlessly."""
    calls = []
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "1")
    monkeypatch.setattr(
        backend_server, "supabase", SimpleNamespace(rpc=_rpc_returning(0, calls))
    )

    backend_server.prune_rate_limit_buckets_once()
    backend_server.prune_rate_limit_buckets_once()

    assert len(calls) == 2


# ---------------------------------------------------------------------------
# The background task
# ---------------------------------------------------------------------------
def test_one_task_per_process(monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "1")
    monkeypatch.setattr(backend_server, "supabase", SimpleNamespace(rpc=_rpc_returning(0)))
    monkeypatch.setattr(backend_server, "RATE_LIMIT_PRUNE_INTERVAL_SECONDS", 30)

    async def scenario():
        try:
            first = backend_server.start_rate_limit_cleanup()
            second = backend_server.start_rate_limit_cleanup()
            assert backend_server._RATE_LIMIT_PRUNE_TASK is not None
            return first, second
        finally:
            await backend_server.stop_rate_limit_cleanup()

    assert asyncio.run(scenario()) == (True, False)


def test_the_task_is_not_started_when_the_limiter_is_local(monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "0")
    monkeypatch.setattr(backend_server, "supabase", SimpleNamespace(rpc=_rpc_returning(0)))

    async def scenario():
        return backend_server.start_rate_limit_cleanup()

    assert asyncio.run(scenario()) is False
    assert backend_server._RATE_LIMIT_PRUNE_TASK is None


def test_the_loop_prunes_repeatedly_and_stops_cleanly(monkeypatch):
    runs = []
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "1")
    monkeypatch.setattr(backend_server, "supabase", SimpleNamespace(rpc=_rpc_returning(0)))
    monkeypatch.setattr(backend_server, "RATE_LIMIT_PRUNE_INTERVAL_SECONDS", 0.01)
    monkeypatch.setattr(
        backend_server, "prune_rate_limit_buckets_once", lambda: runs.append(1) or 0
    )

    async def scenario():
        assert backend_server.start_rate_limit_cleanup() is True
        for _ in range(50):
            if len(runs) >= 2:
                break
            await asyncio.sleep(0.01)
        await backend_server.stop_rate_limit_cleanup()

    asyncio.run(scenario())

    assert len(runs) >= 2
    assert backend_server._RATE_LIMIT_PRUNE_TASK is None


def test_a_failing_pass_does_not_kill_the_loop(monkeypatch):
    runs = []

    def boom():
        runs.append(1)
        raise RuntimeError("store is down")

    monkeypatch.setenv("RATE_LIMIT_ENABLED", "1")
    monkeypatch.setattr(backend_server, "supabase", SimpleNamespace(rpc=_rpc_returning(0)))
    monkeypatch.setattr(backend_server, "RATE_LIMIT_PRUNE_INTERVAL_SECONDS", 0.01)
    monkeypatch.setattr(backend_server, "prune_rate_limit_buckets_once", boom)

    async def scenario():
        backend_server.start_rate_limit_cleanup()
        task = backend_server._RATE_LIMIT_PRUNE_TASK
        for _ in range(50):
            if len(runs) >= 3:
                break
            await asyncio.sleep(0.01)
        alive = not task.done()
        await backend_server.stop_rate_limit_cleanup()
        return alive

    assert asyncio.run(scenario()) is True


def test_stopping_without_a_task_is_a_no_op(monkeypatch):
    monkeypatch.setattr(backend_server, "_RATE_LIMIT_PRUNE_TASK", None)

    asyncio.run(backend_server.stop_rate_limit_cleanup())

    assert backend_server._RATE_LIMIT_PRUNE_TASK is None
