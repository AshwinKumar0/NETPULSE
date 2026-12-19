import asyncio
import json

import pytest

from netpulse import probes, speed


def test_summary_excludes_partial_and_needs_pairs():
    trials = [
        {
            "direction": "upload",
            "complete": True,
            "loaded_ms": [25, 50, 30],
            "seconds": 2,
            "bytes": 1_000_000,
        },
        {
            "direction": "upload",
            "complete": False,
            "loaded_ms": [900],
            "seconds": 10,
            "bytes": 100,
        },
    ]
    r = speed.summary(trials, [10, 12, 14])
    assert r["upload"]["mbps"] == 4 and r["download"]["mbps"] is None
    assert r["upload"]["increase_ms"] == 18
    assert r["upload"]["spread_ms"] == 25
    assert speed.summary(trials, [10])["upload"]["increase_ms"] is None


@pytest.mark.parametrize("direction", ["download", "upload"])
def test_fixed_transfer(direction):
    async def command(*args, stdin_data, timeout):
        assert args[1] == "-q" and "--resolve" in args and "--limit-rate" in args
        assert args[-1].startswith("https://speed.cloudflare.com/")
        assert stdin_data == (bytes(256) if direction == "upload" else None)
        return 0, json.dumps(
            {
                "size_" + direction: 255,
                "time_total": 2,
                "time_pretransfer": 1,
                "time_starttransfer": 1.5,
                "response_code": 200,
            }
        )

    trial, a, b = asyncio.run(
        speed.transfer(command, "curl", "1.1.1.1", direction, 256)
    )
    assert not trial["complete"]
    assert b - a == (0.5 if direction == "download" else 0)


def test_malformed_curl_output_is_incomplete_trial():
    async def command(*args, stdin_data, timeout):
        return 3, "not json"

    trial, a, b = asyncio.run(
        speed.transfer(command, "curl", "1.1.1.1", "download", 256)
    )
    assert trial["complete"] is False and trial["reason"] == "bad_curl_output"
    assert trial["status"] is None and a == b


def test_no_private_speed_endpoint(monkeypatch):
    async def run():
        async def resolve(*args, **kwargs):
            return [(None, None, None, None, ("127.0.0.1", 443))]

        monkeypatch.setattr(asyncio.get_running_loop(), "getaddrinfo", resolve)
        return await speed.sample(None, None, None)

    assert asyncio.run(run())["reason"] == "speed_service_unavailable"


def test_cancellation_stops_load(monkeypatch):
    async def run():
        started = asyncio.Event()
        stopped = asyncio.Event()

        async def resolve(*args, **kwargs):
            return [(None, None, None, None, ("1.1.1.1", 443))]

        async def ping(*args):
            return

        async def transfer(*args):
            started.set()
            try:
                await asyncio.sleep(10)
            finally:
                stopped.set()

        monkeypatch.setattr(asyncio.get_running_loop(), "getaddrinfo", resolve)
        monkeypatch.setattr(speed, "transfer", transfer)
        task = asyncio.create_task(speed.sample(None, None, ping))
        await asyncio.wait_for(started.wait(), 2)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert stopped.is_set()

    asyncio.run(run())


def test_modes_and_time_budget(monkeypatch):
    async def noop(*args, **kwargs):
        return

    monkeypatch.setattr(probes, "endpoints", noop)
    monkeypatch.setattr(probes, "dns_records", noop)
    monkeypatch.setattr(
        speed, "sample", lambda *args: pytest.fail("unexpected transfer")
    )
    assert sum(s for _, s in speed.PLAN) == 12 * speed.MIB
    monkeypatch.setattr(speed, "BUDGET", 75)
    events = []
    for mode, enabled in [
        ("standard", True),
        ("quick", True),
        ("deep", False),
        ("deep", True),
    ]:
        asyncio.run(
            probes.measure(
                "example.org",
                {"mode": mode, "speed_test": enabled},
                lambda *a, **kw: events.append(a),
            )
        )
    assert events == [("speed", "skipped")]
