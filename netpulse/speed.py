"""A bounded, single-stream sample to one fixed speed-test service."""

import asyncio
import ipaddress
import json
import socket
import time
from statistics import median

HOST = "speed.cloudflare.com"
MIB = 1024**2
RATE = 8 * MIB
PLAN = (("download", 4 * MIB), ("upload", 2 * MIB)) * 2
BUDGET = 20


def summary(trials, idle):
    result = {}
    baseline = median(idle) if len(idle) >= 3 else None
    for direction in ("download", "upload"):
        valid = [t for t in trials if t["direction"] == direction and t.get("complete")]
        elapsed = sum(t["seconds"] for t in valid)
        samples = [v for t in valid for v in t["loaded_ms"]]
        loaded = median(samples) if len(samples) >= 3 else None
        result[direction] = {
            "mbps": round(8 * sum(t["bytes"] for t in valid) / elapsed / 1e6, 2)
            if elapsed
            else None,
            "completed": len(valid),
            "samples": len(samples),
            "spread_ms": max(samples) - min(samples) if loaded is not None else None,
            "loaded_ms": loaded,
            "increase_ms": loaded - baseline
            if loaded is not None and baseline is not None
            else None,
        }
    return {"idle_ms": baseline, "idle_samples": idle, "trials": trials, **result}


async def transfer(command, curl, ip, direction, size):
    down = direction == "download"
    addr = f"[{ip}]" if ":" in ip else ip
    path = f"__down?bytes={size}&nonce={time.time_ns()}" if down else "__up"
    args = (
        []
        if down
        else [
            "-H",
            "Expect:",
            "-H",
            "Content-Type: application/octet-stream",
            "--data-binary",
            "@-",
        ]
    )
    code, out = await command(
        curl,
        "-q",
        "--silent",
        "--noproxy",
        "*",
        "--resolve",
        f"{HOST}:443:{addr}",
        "--connect-timeout",
        "2",
        "--max-time",
        "4",
        "--limit-rate",
        str(RATE),
        "--max-filesize",
        str(size if down else 4096),
        "-o",
        "NUL",
        "-w",
        "%{json}",
        *args,
        f"https://{HOST}/{path}",
        timeout=5,
        stdin_data=None if down else bytes(size),
    )
    end = time.monotonic()
    try:
        metrics = json.loads(out)
        count = int(metrics["size_" + direction])
    except (ValueError, KeyError, TypeError):
        # Unparseable curl output is an incomplete transfer trial, not a
        # reason to discard the whole sample as service-unavailable.
        return (
            {
                "direction": direction,
                "status": None,
                "bytes": 0,
                "seconds": 0,
                "complete": False,
                "exit": code,
                "reason": "bad_curl_output",
            },
            end,
            end,
        )
    seconds = metrics["time_total"] - metrics["time_pretransfer"]
    status = metrics["response_code"]
    complete = code == 0 and 200 <= status < 300 and count == size and seconds > 0
    # Approximate the active body window from curl's own transfer timings.
    start = end - seconds
    if down:
        start += max(0, metrics["time_starttransfer"] - metrics["time_pretransfer"])
    else:
        posted = metrics.get("time_posttransfer")
        end = start + posted - metrics["time_pretransfer"] if posted else start
    return (
        {
            "direction": direction,
            "status": status,
            "bytes": count,
            "seconds": seconds,
            "complete": complete,
            "exit": code,
        },
        start,
        end,
    )


async def sample(command, curl, ping):
    trials = []
    idle = []
    ip = None
    reason = None
    started = time.monotonic()

    async def echo():
        values = []

        def collect(method, outcome, **data):
            if outcome == "observed" and data.get("duration") is not None:
                values.append(data["duration"] / 1000)

        try:
            async with asyncio.timeout(0.85):
                await ping(ip, collect, 1)
        except TimeoutError:
            pass
        return values

    try:
        async with asyncio.timeout(BUDGET):
            addresses = await asyncio.get_running_loop().getaddrinfo(
                HOST, 443, type=socket.SOCK_STREAM
            )
            ip = next(
                (a[4][0] for a in addresses if ipaddress.ip_address(a[4][0]).is_global),
                None,
            )
            if not ip:
                raise ValueError
            for _ in range(5):
                idle.extend(await echo())
                await asyncio.sleep(0.08)
            for direction, size in PLAN:
                probes = []
                task = asyncio.create_task(transfer(command, curl, ip, direction, size))
                try:
                    while not task.done() and len(probes) < 32:
                        before = time.monotonic()
                        values = await echo()
                        probes.append((before, time.monotonic(), values))
                        await asyncio.sleep(0.06)
                    trial, start, end = await task
                finally:
                    if not task.done():
                        task.cancel()
                    await asyncio.gather(task, return_exceptions=True)
                trial["loaded_ms"] = [
                    v
                    for a, b, values in probes
                    if start <= a and b <= end
                    for v in values
                ]
                trials.append(trial)
                if len(trials) == 2 and not any(t["complete"] for t in trials):
                    reason = "transfer_incomplete"
                    break
    except TimeoutError:
        reason = "speed_budget_expired"
    except (OSError, ValueError, KeyError, TypeError):
        reason = "speed_service_unavailable"
    if not reason and not all(t["complete"] for t in trials):
        reason = "transfer_incomplete"
    return {
        "service": HOST,
        "address": ip,
        "reason": reason,
        "duration": round((time.monotonic() - started) * 1e6),
        "budget_bytes": sum(size for _, size in PLAN),
        "rate_mbps": round(RATE * 8 / 1e6, 2),
        **summary(trials, idle),
    }
