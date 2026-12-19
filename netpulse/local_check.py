"""Local observations are independent of the destination's replies."""

import ipaddress
import os
import time
import winreg

import psutil

from . import windows_network as win
from .analysis import summarize

GATEWAY_COUNT = 3


def connection_type(device, name):
    label = f"{name} {device.get('description', '')}".casefold()
    kind = device.get("type_id")
    if kind in (23, 131) or any(
        t in label
        for t in ("vpn", "wireguard", "wintun", "tailscale", "openvpn", "tunnel")
    ):
        return "Possible VPN / tunnel"
    if any(t in label for t in ("virtual", "hyper-v", "vmware", "vethernet", "vbox")):
        return "Virtual adapter"
    return {6: "Ethernet", 71: "Wi-Fi", 243: "Cellular", 244: "Cellular"}.get(
        kind, "Other"
    )


def proxy_hint():
    # Never capture server addresses, configuration URLs or proxy credentials.
    if any(os.environ.get(k) for k in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY")):
        return True
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Internet Settings",
        ) as key:
            for field in ("ProxyEnable", "AutoConfigURL"):
                try:
                    if winreg.QueryValueEx(key, field)[0]:
                        return True
                except FileNotFoundError:
                    pass
    except OSError:
        return None
    return False


def snapshot():
    try:
        devices = win.adapters()
        routes = win.defaults(devices)
    except (OSError, AttributeError):
        devices = {}
        routes = None
    for name, d in devices.items():
        d["kind"] = connection_type(d, name)
        del d["description"]
    try:
        cpu = psutil.cpu_times()
        memory = psutil.virtual_memory().percent
        ticks = [cpu.user + cpu.system, cpu.idle]
    except (OSError, psutil.Error):
        memory = ticks = None
    try:
        counters = {
            name: {
                key: getattr(rec, key)
                for key in (
                    "bytes_recv",
                    "bytes_sent",
                    "errin",
                    "errout",
                    "dropin",
                    "dropout",
                )
            }
            for name, rec in psutil.net_io_counters(pernic=True, nowrap=False).items()
            if name in devices
        }
    except (OSError, psutil.Error):
        counters = {}
    return {
        "devices": devices,
        "defaults": routes,
        "proxy": proxy_hint(),
        "memory": memory,
        "ticks": ticks,
        "counters": counters,
        "clock": time.monotonic_ns(),
    }


def best(ip, devices):
    try:
        return win.best_route(ip, devices)
    except (OSError, AttributeError, ValueError):
        return None


def default_choices(routes):
    selected = []
    ties = []
    for family in (4, 6):
        candidates = [r for r in routes or [] if r["family"] == family]
        if not candidates:
            continue
        first = min(candidates, key=lambda r: r["metric"])
        if sum(r["metric"] == first["metric"] for r in candidates) > 1:
            ties.append(family)
        else:
            selected.append(first)
    return selected, ties


class Monitor:
    def __init__(self, store, ping):
        self.store = store
        self.ping = ping
        self.start = snapshot()
        self.destinations = {}
        self.tested = set()
        store("local_start", "observed", **self.start)

    def schedule(self, group, selected, reference):
        devices = self.start["devices"]
        for ip in selected.values():
            route = best(ip, devices)
            self.destinations[ip] = route
            self.store(
                "local_route",
                "observed" if route else "unavailable",
                destination=ip,
                reference=reference,
                route=route,
            )
            if not reference and route:
                self.schedule_gateway(group, route)
        if not selected and not reference:
            # When DNS fails, a unique preferred default can still be tested.
            choices, _ = default_choices(self.start["defaults"])
            for route in choices:
                self.schedule_gateway(group, route)

    def schedule_gateway(self, group, route):
        address = route.get("gateway")
        if not address or not route["adapter"] or (address, route["adapter"]) in self.tested:
            return
        try:
            ip = ipaddress.ip_address(address)
        except ValueError:
            return
        if ip.is_loopback or ip.is_unspecified or ip.is_multicast:
            return
        # The same gateway address reached via two adapters is two distinct
        # local paths; probe and report each adapter separately.
        self.tested.add((address, route["adapter"]))

        def emit(method, outcome, **data):
            self.store(
                "gateway_icmp",
                outcome,
                gateway=address,
                family=ip.version,
                adapter=route["adapter"],
                **data,
            )

        group.create_task(self.ping(address, emit, GATEWAY_COUNT))

    def finish(self):
        end = snapshot()
        after = {ip: best(ip, end["devices"]) for ip in self.destinations}
        self.store("local_end", "observed", routes=after, **end)


def usage(start, end):
    a, b = start.get("ticks"), end.get("ticks")
    cpu = None
    if a and b:
        busy, idle = b[0] - a[0], b[1] - a[1]
        if busy >= 0 and idle >= 0 and busy + idle > 0:
            cpu = round(100 * busy / (busy + idle), 1)
    elapsed = (end["clock"] - start["clock"]) / 1e9
    traffic = {}
    for name, previous in start["counters"].items():
        current = end["counters"].get(name)
        if not current or elapsed <= 0:
            continue
        delta = {key: current[key] - n for key, n in previous.items()}
        if min(delta.values()) < 0:
            continue
        traffic[name] = {
            "in_mbps": round(8 * delta["bytes_recv"] / elapsed / 1e6, 3),
            "out_mbps": round(8 * delta["bytes_sent"] / elapsed / 1e6, 3),
            "errors": delta["errin"] + delta["errout"],
            "drops": delta["dropin"] + delta["dropout"],
        }
    return {
        "cpu": cpu,
        "memory": end["memory"],
        "elapsed": round(elapsed, 2),
        "traffic": traffic,
    }


def report_local(run):
    rows = run["observation"]
    start = next((r["detail"] for r in rows if r["method"] == "local_start"), None)
    if not start:
        return None
    end = next((r["detail"] for r in rows if r["method"] == "local_end"), None)
    planned = [r["detail"] for r in rows if r["method"] == "local_route"]
    default, ties = default_choices(start["defaults"])
    active = set()
    changed = False
    paths = []
    for event in planned:
        ip = event["destination"]
        ref = event["reference"]
        first = event["route"]
        if first and first["adapter"]:
            active.add(first["adapter"])
        actual = next(
            (
                r["adapter"]
                for r in reversed(rows)
                if r["remote_ip"] == ip
                and r["method"]
                in (("reference_https",) if ref else ("https", "https_retry"))
                and r["adapter"]
            ),
            None,
        )
        if actual:
            active.add(actual)
        last = end["routes"].get(ip) if end else None
        if (end and first != last) or (
            actual and first and first["adapter"] and actual != first["adapter"]
        ):
            changed = True
        paths.append(
            {
                "ip": ip,
                "side": "Reference" if ref else "Target",
                "before": first,
                "after": last,
                "actual": actual,
            }
        )
    if not active:
        active.update(r["adapter"] for r in default)
    if end:
        changed = changed or any(
            start["devices"].get(n) != end["devices"].get(n) for n in active
        )
        changed = (
            changed
            or start["defaults"] != end["defaults"]
            or start["proxy"] != end["proxy"]
        )
    gates = []
    attempts = [r for r in rows if r["method"] == "gateway_icmp"]
    for ip, adapter_name in dict.fromkeys(
        (r["detail"]["gateway"], r["adapter"]) for r in attempts
    ):
        samples = [
            r
            for r in attempts
            if r["detail"]["gateway"] == ip and r["adapter"] == adapter_name
        ]
        gates.append(
            {
                "ip": ip,
                "adapter": samples[0]["adapter"],
                "family": samples[0]["family"],
                "planned": GATEWAY_COUNT,
                "samples": [
                    {
                        "outcome": r["outcome"],
                        "us": r["duration_us"],
                        "below": r["detail"].get("below_ms"),
                        "reason": r["detail"].get("reason"),
                    }
                    for r in samples
                ],
                **summarize(samples),
            }
        )
    load = usage(start, end) if end else {"traffic": {}}
    devices = []
    for a in run["context"].get("adapters", []):
        name = a["name"]
        if all(ipaddress.ip_address(ip).is_loopback for ip in a["ips"]):
            continue
        dev = start["devices"].get(name, {})
        devices.append(
            {
                **a,
                "kind": dev.get("kind"),
                "dns": dev.get("dns"),
                "active": name in active,
                "load": load["traffic"].get(name),
            }
        )
    devices.sort(key=lambda d: not d["active"])
    notes = []
    if changed:
        notes.append(
            "The connection changed or the observed adapter differed. Repeat the check on one stable connection before comparing times."
        )
    if ties:
        notes.append(
            "More than one default route has the same priority for "
            + " and ".join(f"IPv{n}" for n in ties)
            + ". Check the adapter used for each site."
        )
    if start["proxy"]:
        notes.append(
            "A proxy setting was detected. NetPulse checks HTTPS directly, so a browser may take a different path."
        )
    if any(
        a["active"] and a["kind"] in ("Possible VPN / tunnel", "Virtual adapter")
        for a in devices
    ):
        notes.append(
            "A virtual adapter or possible tunnel is active. Confirm whether your browser uses the same connection."
        )
    if any(
        a["active"] and a["load"] and (a["load"]["errors"] or a["load"]["drops"])
        for a in devices
    ):
        notes.append(
            "Adapter error or drop counters increased. Check the local link and repeat while other traffic is quiet."
        )
    # Provisional interference heuristic: sustained near-saturation CPU during
    # the measurement window can inflate local timings. This is a note only;
    # it never changes a verdict or a confidence level by itself.
    if load.get("cpu") is not None and load["cpu"] >= 85:
        notes.append(
            f"High average CPU use ({load['cpu']:g}%) during this check may have skewed local timings. Repeat while the computer is quiet before comparing delays."
        )
    if not end:
        title = "Local check incomplete"
    elif changed:
        title = "Connection changed during the check"
    elif not gates:
        title = "No gateway sample available"
        notes.append(
            "Some routes go directly to a device or tunnel. An unavailable gateway test cannot establish an outage."
        )
    elif any(g["missed"] for g in gates):
        title = (
            "Some gateway pings went unanswered"
            if any(g["replies"] for g in gates)
            else "No confirmed gateway replies"
        )
        if any(
            r["method"] in ("https", "https_retry") and r["detail"].get("status")
            for r in rows
        ):
            notes.append(
                "The website responded. A router may ignore pings while forwarding traffic normally."
            )
        else:
            notes.append(
                "Check Wi-Fi or the Ethernet cable and try another site. A missed ping alone cannot locate the problem."
            )
    elif any(g["replies"] < g["planned"] for g in gates):
        title = "Gateway check incomplete"
        notes.append(
            "Some samples were interrupted or unusable. They do not count as missed replies."
        )
    else:
        title = "All gateway pings received replies"
        notes.append(
            "The router replied during this short sample. Check the destination results separately."
        )
    return {
        "devices": devices,
        "defaults": start["defaults"],
        "proxy": start["proxy"],
        "paths": paths,
        "changed": changed,
        "gateways": gates,
        "notes": notes,
        "title": title,
        "cpu": load.get("cpu"),
        "memory": load.get("memory"),
        "elapsed": load.get("elapsed"),
    }
