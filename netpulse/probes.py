"""Windows adapters. Only numeric addresses returned by the system resolver reach ping."""

import asyncio
import ipaddress
import os
import re
import socket
import subprocess
import time
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urlunsplit

import psutil

from . import certificates, speed
from .advanced import trace
from .database import MODES, OPTIONS
from .dns_checks import dns_records
from .local_check import Monitor

SYSTEM = Path(os.environ["SystemRoot"]) / "System32"
PING, CURL = SYSTEM / "PING.EXE", SYSTEM / "curl.exe"


def host_name(value):
    try:
        name = value.strip().rstrip(".").encode("idna").decode("ascii").lower()
    except UnicodeError:
        raise ValueError("Invalid hostname")
    labels = name.split(".")
    if (
        len(name) > 253
        or labels[-1].isdigit()
        or not all(
            re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
            for label in labels
        )
    ):
        raise ValueError(
            "Enter a hostname such as example.com without a protocol, path or port."
        )
    return name


def context():
    stats = psutil.net_if_stats()
    adapters = []
    for name, addresses in psutil.net_if_addrs().items():
        if name not in stats or not stats[name].isup:
            continue
        ips = [
            a.address.split("%")[0]
            for a in addresses
            if a.family in (socket.AF_INET, socket.AF_INET6)
        ]
        if ips:
            adapters.append(
                {
                    "name": name,
                    "ips": ips,
                    "mtu": stats[name].mtu,
                    "speed_mbps": stats[name].speed,
                }
            )
    return {
        "adapters": adapters,
        "ipv6": socket.has_ipv6,
        "https": CURL.exists(),
        "icmp": PING.exists(),
        "interface": "automatic",
    }


async def command(exe, *args, timeout, stdin_data=None):
    process = await asyncio.create_subprocess_exec(
        str(exe),
        *args,
        stdin=subprocess.PIPE if stdin_data is not None else subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    try:
        async with asyncio.timeout(timeout):
            out, _ = await process.communicate(stdin_data)
        return process.returncode, out.decode("utf-8", "replace")
    finally:
        if process.returncode is None:
            try:
                process.kill()
            except ProcessLookupError:
                pass
            await process.wait()


async def ping(ip, emit, count=3):
    limit = OPTIONS["ping_timeout_ms"]
    for attempt in range(1, count + 1):
        args = {"attempt": attempt, "timeout_ms": limit}
        try:
            code, out = await command(
                PING, "-n", "1", "-w", str(limit), ip, timeout=limit / 1000 + 2
            )
        except TimeoutError:
            emit("icmp", "timeout", reason="command_timeout", **args)
            continue
        except OSError:
            emit("icmp", "unavailable", reason="ping_unavailable", **args)
            return
        match = re.search(r"([<=])\s*(\d+)\s*ms\b", out, re.IGNORECASE)
        if code == 0 and match:
            bounded = match[1] == "<"
            emit(
                "icmp",
                "observed",
                duration=None if bounded else int(match[2]) * 1000,
                below_ms=int(match[2]) if bounded else None,
                **args,
            )
        elif "timed out" in out.lower():
            emit("icmp", "timeout", reason="no_reply", **args)
        else:
            emit(
                "icmp",
                "error",
                reason="ping_error" if code else "unrecognized_reply",
                **args,
            )
        if attempt < count:
            await asyncio.sleep(0.35)


async def _web_request(host, ip, adapters, url, method, limit):
    """One pinned request. Keep the redirect URL in memory only."""
    address = f"[{ip}]" if ":" in ip else ip
    fields = (
        "http_code",
        "time_connect",
        "time_appconnect",
        "time_starttransfer",
        "time_total",
        "local_ip",
        "redirect_url",
    )
    fmt = "|".join("%{" + field + "}" for field in fields)
    # Use an ordinary GET without a Range header so the server reports its usual
    # status. Discard the body and cap the transfer, including on older curl.
    options = (
        ["--head"]
        if method == "HEAD"
        else ["--max-filesize", "1024", "--limit-rate", "16K"]
    )
    try:
        code, out = await command(
            CURL,
            "-q",
            "--silent",
            "--globoff",
            "--proto",
            "=https",
            *options,
            "--noproxy",
            "*",
            "--max-time",
            f"{limit:.3f}",
            "--resolve",
            f"{host}:443:{address}",
            "--output",
            os.devnull,
            "--write-out",
            fmt + certificates.MARKER + "%{certs}",
            "--config",
            "-",
            stdin_data=f'url = "{url}"\n'.encode("ascii"),
            timeout=limit + 1,
        )
    except TimeoutError:
        return "timeout", {"reason": "command_timeout"}, ""
    except OSError:
        return "unavailable", {"reason": "curl_unavailable"}, ""
    try:
        out, _, raw_certificates = out.replace("\r\n", "\n").partition(
            certificates.MARKER
        )
        status, tcp, tls, first, total, local, *redirect = out.strip().split("|", 6)
        tcp, tls, first, total = [
            round(float(x) * 1e6) for x in [tcp, tls, first, total]
        ]
        status = int(status) or None
    except ValueError:
        return "error", {"reason": "timing_unavailable", "exit_code": code}, ""
    adapter = next((a["name"] for a in adapters if local in a["ips"]), None)
    # Exit 63 is the deliberate response size limit. A verified status is
    # sufficient here even when the body would exceed that limit.
    capped = method == "GET" and code == 63 and bool(status and tls)
    reason = {
        7: "connection_failed",
        28: "request_timeout",
        35: "tls_negotiation",
        60: "certificate_validation",
    }.get(code)
    outcome = "observed" if not code or capped else "timeout" if code == 28 else "error"
    data = {
        "adapter": adapter,
        "duration": total or None,
        "status": status,
        "exit_code": code,
        "reason": (reason or "curl_error") if code and not capped else None,
        "tcp_ready_us": tcp or None,
        "tls_us": tls - tcp if tls >= tcp > 0 else None,
        "ttfb_us": first or None,
        "tls_verified": False if code == 60 else True if tls else None,
        "certificate": certificates.describe(raw_certificates),
        "origin": "curl start",
        "proxy": "direct",
    }
    if capped:
        data["body_limited"] = True
    return outcome, data, redirect[0] if redirect else ""


def _destination(current, location):
    """Accept only HTTPS hostnames on port 443. Rebuild the URL curl will use."""
    if not location or len(location) > 4096 or re.search(r'[^!-~]|["\\]', location):
        raise ValueError
    parts = urlsplit(urljoin(current, location))
    if (
        parts.scheme != "https"
        or not parts.hostname
        or parts.username is not None
        or parts.port not in (None, 443)
    ):
        raise ValueError
    name = host_name(parts.hostname)
    if parts.netloc.lower() not in (name, name + ":443"):
        raise ValueError
    return name, urlunsplit(("https", name, parts.path or "/", parts.query, ""))


async def _redirect_ip(name, original_ip):
    """Pin a public address in the tested family before starting another request."""
    if "." not in name:
        return None
    family = socket.AF_INET6 if ":" in original_ip else socket.AF_INET
    answers = await asyncio.get_running_loop().getaddrinfo(
        name + ".", 443, family=family, type=socket.SOCK_STREAM
    )
    for _, _, _, _, sockaddr in answers:
        address = ipaddress.ip_address(sockaddr[0])
        if (
            address.is_global
            and not address.is_multicast
            and address.version == ipaddress.ip_address(original_ip).version
            and not getattr(address, "ipv4_mapped", None)
        ):
            return str(address)
    return None


async def _follow(host, ip, adapters, url, first, location, follow):
    method = "HEAD"
    seen = {(method, url)}
    addresses = {host: ip}
    redirects = 0
    current = first
    while True:
        status = current["status"]
        if status == 405 and method == "HEAD":
            method = "GET"
        elif status in (301, 302):
            if redirects >= 5:
                return "redirect_limit"
            if not location:
                return "missing_location"
            try:
                host, url = _destination(url, location)
            except ValueError:
                return "blocked_destination"
            redirects += 1
        else:
            follow["final_status"] = status
            return None
        if (method, url) in seen:
            return "redirect_loop"
        seen.add((method, url))
        if host not in addresses:
            try:
                new_ip = await _redirect_ip(host, ip)
            except OSError:
                return "lookup_failed"
            if not new_ip:
                return "no_public_address"
            addresses[host] = new_ip
        outcome, current, location = await _web_request(
            host, addresses[host], adapters, url, method, OPTIONS["https_timeout_s"]
        )
        follow["steps"].append(
            dict(
                method=method,
                hostname=host,
                ip=addresses[host],
                outcome=outcome,
                **current,
            )
        )
        if (
            outcome != "observed"
            or not current.get("status")
            or not current.get("tls_verified")
        ):
            return current.get("reason") or "no_reply"


async def https(host, ip, adapters, emit):
    url = f"https://{host}/"
    outcome, data, location = await _web_request(
        host, ip, adapters, url, "HEAD", OPTIONS["https_timeout_s"]
    )
    data["request"] = "HEAD /"
    if (
        outcome == "observed"
        and data.get("tls_verified")
        and data.get("status") in (301, 302, 405)
    ):
        follow = data["follow_up"] = {"steps": [], "final_status": None}
        try:
            # One shared follow-up budget, still subject to the run-wide deadline.
            async with asyncio.timeout(OPTIONS["https_timeout_s"]):
                follow["stop_reason"] = await _follow(
                    host, ip, adapters, url, data, location, follow
                )
        except TimeoutError:
            follow["stop_reason"] = "request_timeout"
        except asyncio.CancelledError:
            follow["stop_reason"] = "interrupted"
            emit("https", outcome, **data)
            raise
    emit("https", outcome, **data)


async def measure(host, ctx, store):
    settings = MODES[ctx.get("mode", "quick")]
    started = time.monotonic()
    monitor = Monitor(store, ping) if ctx.get("check_local") else None
    try:
        async with asyncio.TaskGroup() as group:
            if "resolvers" in settings:
                group.create_task(dns_records(host, store, settings))
            group.create_task(endpoints(host, ctx, store, settings, monitor=monitor))
            if ctx.get("reference"):
                group.create_task(
                    endpoints(
                        ctx["reference"],
                        ctx,
                        store,
                        settings,
                        reference=True,
                        monitor=monitor,
                    )
                )
    finally:
        if monitor:
            monitor.finish()
    if ctx.get("mode") == "deep" and ctx.get("speed_test"):
        if time.monotonic() - started + speed.BUDGET + 1 >= settings["total_timeout_s"]:
            store("speed", "skipped", reason="insufficient_time")
            return
        result = await speed.sample(command, CURL, ping)
        ok = any(t["complete"] for t in result["trials"])
        store("speed", "observed" if ok else "unavailable", **result)


async def lookup(host, emit, method):
    start = time.perf_counter_ns()
    try:
        async with asyncio.timeout(OPTIONS["dns_timeout_s"]):
            answers = await asyncio.get_running_loop().getaddrinfo(
                host, 443, type=socket.SOCK_STREAM
            )
    except (socket.gaierror, TimeoutError) as exc:
        emit(
            method,
            "timeout" if isinstance(exc, TimeoutError) else "error",
            reason="lookup_failed",
            system_code=getattr(exc, "errno", None),
            resolver="system",
        )
        return None
    addresses = list(dict.fromkeys(item[4][0] for item in answers))
    emit(
        method,
        "observed",
        duration=(time.perf_counter_ns() - start) // 1000,
        answers=addresses,
        resolver="system",
    )
    return addresses


RETRY_REASONS = (
    "connection_failed",
    "request_timeout",
    "command_timeout",
    "tls_negotiation",
)


async def check_web(host, ip, ctx, emit, reference, fallback=None):
    """HTTPS on the primary address, then one alternative address on transport
    failure, then (in Standard/Deep) one retry. Certificate failures and
    recorded HTTP responses are never retried or replaced: the responder
    answered, so an alternative address would answer a different question."""

    def capture(slot, emitfn, retry=False):
        def record(method, outcome, **data):
            slot["repeat"] = data.get("reason") in RETRY_REASONS
            emitfn(
                "https_retry"
                if retry
                else "reference_https"
                if reference
                else method,
                outcome,
                hostname=host,
                **data,
            )

        return record

    slot = {}
    await https(host, ip, ctx["adapters"], capture(slot, emit))
    target_ip, target_emit = ip, emit
    if slot.get("repeat") and fallback:
        # Q66: a dead first address must not hide a working alternative in
        # the same family. Only the next eligible address is bounded here.
        target_ip, target_emit = fallback
        slot = {}
        await https(host, target_ip, ctx["adapters"], capture(slot, target_emit))
    if not reference and slot.get("repeat") and ctx.get("mode", "quick") != "quick":
        await asyncio.sleep(0.6)
        await https(
            host,
            target_ip,
            ctx["adapters"],
            capture({}, target_emit, retry=True),
        )


async def endpoints(host, ctx, store, settings, reference=False, monitor=None):
    def record(method, outcome, **data):
        store(method, outcome, hostname=host, **data)

    addresses = await lookup(host, record, "reference_dns" if reference else "dns")
    if addresses is None and not reference and ctx.get("mode", "quick") != "quick":
        await asyncio.sleep(0.6)
        addresses = await lookup(host, record, "dns_retry")
    selected = {}
    alternatives = {}
    for ip in addresses or []:
        addr = ipaddress.ip_address(ip)
        if addr.is_multicast or addr.is_unspecified or addr.is_link_local:
            continue
        if addr.version in selected:
            alternatives.setdefault(addr.version, ip)
        else:
            selected[addr.version] = ip
    if not selected and addresses is not None:
        record(
            "reference_https" if reference else "https",
            "skipped",
            reason="no_eligible_address",
        )
    async with asyncio.TaskGroup() as group:
        if monitor:
            monitor.schedule(group, selected, reference)
        for family, ip in selected.items():

            def emit(method, outcome, *, family=family, ip=ip, **kwargs):
                store(method, outcome, family=family, ip=ip, **kwargs)

            fallback = None
            if alt := alternatives.get(family):

                def alt_emit(method, outcome, *, family=family, ip=alt, **kwargs):
                    store(method, outcome, family=family, ip=ip, **kwargs)

                fallback = (alt, alt_emit)
            group.create_task(check_web(host, ip, ctx, emit, reference, fallback))
            if not reference:
                group.create_task(ping(ip, emit, settings["ping_count"]))
            if "hop_limit" in settings:

                def route_emit(method, outcome, *, emit=emit, **kwargs):
                    emit(
                        "reference_" + method if reference else method,
                        outcome,
                        **kwargs,
                    )

                if reference:
                    group.create_task(ping(ip, route_emit, settings["ping_count"]))
                group.create_task(trace(ip, route_emit, command, SYSTEM, settings))
                group.create_task(certificates.handshake(host, ip, emit, reference))
