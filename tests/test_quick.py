import asyncio
from contextlib import contextmanager

import pytest
from fastapi.testclient import TestClient

from netpulse.api import application
from netpulse.probes import host_name, measure


@contextmanager
def client(folder, probe):
    app = application(folder / "history.sqlite", "http://testserver", "secret", probe)
    with TestClient(app, headers={"x-netpulse": "secret"}) as session:
        yield session


async def fixture(name, ctx, store):
    store("dns", "observed", duration=100, answers=["192.0.2.1"])
    store("icmp", "timeout", family=4, ip="192.0.2.1")
    store("https", "observed", family=4, ip="192.0.2.1", status=403)


async def delayed(name, ctx, store):
    store("dns", "observed", answers=["192.0.2.1"])
    await asyncio.sleep(100)


base = "/api/v1/runs"


def start(c):
    response = c.post(base, json={"hostname": "Example.COM"})
    assert response.status_code == 202
    return base + "/" + response.json()["id"]


def test_history(tmp_path):
    with client(tmp_path, fixture) as c:
        path = start(c)
        report = c.get(path + "/report").json()
        assert report["state"] == "complete"
        assert report["observation"][1]["duration_us"] is None
        assert report["finding"][0]["verdict"] == "unrated"
        assert (
            report["finding_evidence"][0]["observation_id"]
            == report["observation"][2]["id"]
        )
        assert c.get(base).json()["items"][0]["hostname"] == "example.com"
    with client(tmp_path, delayed) as c:
        assert c.get(path + "/report").json() == report


def test_cancel(tmp_path):
    with client(tmp_path, delayed) as c:
        path = start(c)
        assert c.get(path + "/report").status_code == 409
        assert c.post(base, json={"hostname": "example.org"}).status_code == 409
        a = c.post(path + "/cancel").json()
        assert a["state"] == "cancelled"
        assert len(a["observation"]) == 1
        assert a == c.post(path + "/cancel").json()
        assert c.get(path + "/report").json() == a


def test_shutdown(tmp_path):
    with client(tmp_path, delayed) as c:
        path = start(c)
    with client(tmp_path, fixture) as c:
        assert c.get(path).json()["state"] == "cancelled"


def test_session(tmp_path):
    with client(tmp_path, fixture) as c:
        for headers in [
            {"origin": "http://other"},
            {"host": "other"},
            {"x-netpulse": ""},
        ]:
            assert c.get(base, headers=headers).status_code == 403
        assert c.get(base + "/unknown").status_code == 404
        assert c.post(base, json={"hostname": "https://example.com"}).status_code == 422
        assert (
            c.post(
                base, json={"hostname": "example.com", "mode": "unsupported"}
            ).status_code
            == 422
        )


@pytest.mark.parametrize(
    "value", ["", "host/x", "-n", "a b", "abc:80", "127.0.0.1", "a..b"]
)
def test_invalid(value):
    with pytest.raises(ValueError):
        host_name(value)


def test_resolver_error(tmp_path, monkeypatch):
    import socket

    def fail(*args, **kwargs):
        raise socket.gaierror(11001, "not found")

    monkeypatch.setattr(socket, "getaddrinfo", fail)
    events = []
    asyncio.run(measure("missing.invalid", {}, lambda *a, **kw: events.append(a)))
    assert events == [("dns", "error")]


@pytest.mark.parametrize(
    "failure,result", [(TimeoutError, "timeout"), (FileNotFoundError, "unavailable")]
)
def test_tool_errors(monkeypatch, failure, result):
    from netpulse import probes

    async def command(*args, **kwargs):
        raise failure()

    monkeypatch.setattr(probes, "command", command)
    events = []

    def record(method, outcome, **kwargs):
        events.append((method, outcome))

    asyncio.run(probes.ping("192.0.2.1", record))
    asyncio.run(probes.https("example.test", "192.0.2.1", [], record))
    assert events[0] == ("icmp", result)
    assert events[-1] == ("https", result)


def test_dual_stack(monkeypatch):
    import socket

    from netpulse import probes

    def lookup(*args, **kwargs):
        return [
            (socket.AF_INET, 1, 6, "", ("192.0.2.1", 443)),
            (socket.AF_INET, 1, 6, "", ("192.0.2.2", 443)),
            (socket.AF_INET6, 1, 6, "", ("2001:db8::1", 443, 0, 0)),
        ]

    async def command(tool, *args, **kwargs):
        if tool == probes.PING:
            return 1, "Request timed out."
        return 0, "200|0.020|0.045|0.126|0.130|192.0.2.10"

    monkeypatch.setattr(socket, "getaddrinfo", lookup)
    monkeypatch.setattr(probes, "command", command)
    events = []
    asyncio.run(
        measure(
            "example.test",
            {"adapters": []},
            lambda m, o, **kw: events.append((m, o, kw)),
        )
    )
    http = [kw for m, o, kw in events if m == "https" and o == "observed"]
    assert {e["family"] for e in http} == {4, 6}
    assert len(http) == 2 and all(e["tls_us"] == 25000 for e in http)
    assert sum(o == "timeout" for m, o, kw in events) == 6


def test_dead_first_address_falls_back_to_alternative(monkeypatch):
    import socket

    from netpulse import probes

    def lookup(*args, **kwargs):
        return [
            (socket.AF_INET, 1, 6, "", ("192.0.2.1", 443)),
            (socket.AF_INET, 1, 6, "", ("192.0.2.2", 443)),
        ]

    async def command(tool, *args, **kwargs):
        if tool == probes.PING:
            return 1, "Request timed out."
        if any("192.0.2.1" in arg for arg in args):
            return 7, "0|0|0|0|0|192.0.2.10|"
        return 0, "200|0.020|0.045|0.126|0.130|192.0.2.10"

    monkeypatch.setattr(socket, "getaddrinfo", lookup)
    monkeypatch.setattr(probes, "command", command)
    events = []
    asyncio.run(
        measure(
            "example.test",
            {"adapters": []},
            lambda m, o, **kw: events.append((m, o, kw)),
        )
    )
    https = [(o, kw) for m, o, kw in events if m == "https"]
    assert ("error", "192.0.2.1") in [(o, kw["ip"]) for o, kw in https]
    assert ("observed", "192.0.2.2") in [(o, kw["ip"]) for o, kw in https]
    assert all(kw["ip"] != "192.0.2.2" or o == "observed" for o, kw in https)


def test_command_center_preserves_targets(tmp_path):
    with client(tmp_path, fixture) as c:
        watch = "/api/v1/monitor"
        before = c.get(watch).json()["fleet"]["sites"]
        assert len(before) == 2
        response = c.post(
            base, json={"hostname": before[1]["host"], "keep_targets": True}
        )
        assert response.status_code == 202
        after = c.get(watch).json()["fleet"]["sites"]
        assert [s["host"] for s in before] == [s["host"] for s in after]
        assert all(s["reading"]["web"] is None for s in after)


def test_appearance_is_local_and_survives_reopen(tmp_path):
    url = "/api/v1/appearance"
    with client(tmp_path, fixture) as c:
        run = start(c)
        settings = c.get(url).json()
        assert settings["scheme"] == "System"
        settings.update(scheme="Dark", restore=True, lastView=25, split=[55, 61, 450])
        assert c.post(url, json=settings).is_success
        assert c.post(url, json={"lastView": 51}).status_code == 422
        assert c.post(url, json={"verify_online": True}).status_code == 422
    with client(tmp_path, fixture) as c:
        assert c.get(url).json() == settings
        assert c.get(run).json()["hostname"] == "example.com"


def test_damaged_appearance_does_not_block_history(tmp_path):
    with client(tmp_path, fixture) as c:
        run = start(c)
        (tmp_path / "appearance.json").write_text("bad")
        assert c.get("/api/v1/appearance").json()["scheme"] == "System"
        assert c.get(run).is_success
