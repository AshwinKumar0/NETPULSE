"""NetPulse Windows portable entry point."""

import ctypes
import json
import msvcrt
import re
import secrets
import socket
import sqlite3
import sys
import tempfile
import threading
import time
import traceback
import urllib.parse
import urllib.request
from pathlib import Path

import uvicorn
import webview

from netpulse import supportlog
from netpulse.api import application
from netpulse.noc import management
from netpulse.path_report import escalation


def export_key_valid(key):
    """Accept only the management pseudo-key or a run-id shaped key."""
    return isinstance(key, str) and (
        key == "management"
        or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]*", key) is not None
    )


def write_export(path, text):
    """Write an export via a same-directory temp file, then replace."""
    path = Path(path)
    tmp = path.with_name(path.name + ".tmp-" + secrets.token_hex(4))
    try:
        tmp.write_text(text, encoding="utf8")
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def launch(folder, hidden_test=None, *, monitoring=True):
    folder.mkdir(parents=True, exist_ok=True)
    try:
        supportlog.configure(folder)
    except Exception:  # noqa: BLE001 - logging must never block startup
        pass
    with (folder / "session.lockfile").open("a+b") as lock, socket.socket() as sock:
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            raise RuntimeError(
                "NetPulse is already open or this data folder is locked."
            )
        sock.bind(("127.0.0.1", 0))
        origin = f"http://127.0.0.1:{sock.getsockname()[1]}"
        token = secrets.token_hex(32)
        icons = []

        def balloon(host, event, *, preview=False):
            from System import Action
            from System.Drawing import SystemIcons
            from System.Windows.Forms import NotifyIcon, ToolTipIcon

            def show():
                if preview:
                    test = NotifyIcon()
                    try:
                        test.Icon = SystemIcons.Information
                        test.BalloonTipTitle = "NetPulse"
                        test.BalloonTipText = event
                        test.BalloonTipIcon = ToolTipIcon.Warning
                    finally:
                        test.Dispose()
                    return
                if not icons:
                    icon = NotifyIcon()
                    icon.Icon = SystemIcons.Information
                    icon.Text = "NetPulse monitoring"
                    icon.Visible = True
                    icons.append(icon)
                    window.native.FormClosed += lambda *_: icon.Dispose()
                icons[0].ShowBalloonTip(
                    6000,
                    "NetPulse · " + event,
                    host,
                    ToolTipIcon.Info
                    if event.startswith("Recovered")
                    else ToolTipIcon.Warning,
                )

            window.native.Invoke(Action(show))

        app = application(
            folder / "history.sqlite",
            origin,
            token,
            monitoring=monitoring,
            notify=balloon if not hidden_test else None,
        )
        server = uvicorn.Server(
            uvicorn.Config(
                app,
                log_config=None,
                access_log=False,
                proxy_headers=False,
                loop="asyncio",
                http="h11",
                ws="none",
                lifespan="on",
            )
        )
        worker = threading.Thread(target=server.run, kwargs={"sockets": [sock]})
        worker.start()
        try:
            deadline = time.monotonic() + 15
            while not server.started:
                if not worker.is_alive() or time.monotonic() > deadline:
                    raise RuntimeError(
                        "Cannot open local history. Check the data folder and database version."
                    )
                time.sleep(0.05)

            class Bridge:
                def save_report(self, key, session, support=False):
                    if session != token or not export_key_valid(key):
                        raise ValueError("Invalid export request")
                    req = urllib.request.Request(
                        f"{origin}/api/v1/management"
                        if key == "management"
                        else f"{origin}/api/v1/runs/{urllib.parse.quote(key, safe='')}/report",
                        headers={"x-netpulse": token},
                    )
                    with urllib.request.build_opener(
                        urllib.request.ProxyHandler({})
                    ).open(req, timeout=5) as response:
                        data = json.load(response)
                    ext = (
                        "html" if key == "management" else "txt" if support else "json"
                    )
                    files = window.create_file_dialog(
                        webview.FileDialog.SAVE,
                        save_filename=f"NetPulse-{key}.{ext}",
                        file_types=(
                            "Management report (*.html)"
                            if key == "management"
                            else "Support report (*.txt)"
                            if support
                            else "JSON (*.json)",
                        ),
                    )
                    if not files:
                        return False
                    path = Path(files if isinstance(files, str) else files[0])
                    if path.suffix.lower() != "." + ext:
                        raise ValueError("Select a ." + ext + " file")
                    write_export(
                        path,
                        management(data)
                        if key == "management"
                        else escalation(data)
                        if support
                        else json.dumps(data, indent=2),
                    )
                    return True

            window = webview.create_window(
                "NetPulse | Network diagnostics",
                origin,
                js_api=Bridge(),
                width=1250,
                height=805,
                min_size=(720, 520),
                background_color="#090f1a",
                hidden=bool(hidden_test),
            )

            def ready():
                if hidden_test:
                    try:
                        balloon("example.com", "Check", preview=True)
                        window.run_js("window.netPulseNotificationReady=true")
                    except Exception:  # noqa: BLE001 - surface notification failure to smoke tests
                        window.run_js("window.netPulseNotificationReady=false")
                if window.get_current_url().rstrip("/") == origin:
                    window.run_js(f'window.netPulseStart("{token}")')

            def require_edge(renderer):
                return renderer == "edgechromium"

            window.events.initialized += require_edge
            window.events.loaded += ready
            webview.start(hidden_test, window, gui="edgechromium", private_mode=True)
            if webview.renderer != "edgechromium":
                raise RuntimeError(
                    "Install Microsoft Edge WebView2 Runtime to open NetPulse."
                )
        finally:
            server.should_exit = True
            worker.join()


def verify(live=False):
    """Verify the packaged UI. Only --live-test contacts example.com."""
    import dns._asyncio_backend
    import dns._features
    import dns.rdata

    if not dns._features.have("doh"):
        raise RuntimeError("Encrypted DNS support missing")

    from netpulse.advanced import networks
    from netpulse.atlas import BUNDLE, lookup

    loc = lookup(BUNDLE, ["1.1.1.1"])
    if (
        not loc["city_date"]
        or not loc["asn_date"]
        or not loc["locations"]["1.1.1.1"].get("country")
    ):
        raise RuntimeError("Local map data unavailable")

    if (
        not dns._asyncio_backend.Backend
        or dns.rdata.from_text("IN", "AAAA", "::1").address != "::1"
    ):
        raise RuntimeError("DNS backend missing")
    imported, known = networks(["1.1.1.1"])
    if not imported or "1.1.1.1" not in known:
        raise RuntimeError("Offline ASN data unavailable")
    ready = threading.Event()
    failures = []

    def check(window):
        try:
            for _ in range(100):
                if window.evaluate_js("!!document.querySelector('.ccNav')"):
                    window.evaluate_js(
                        "document.querySelectorAll('.ccNav button')[1].click()"
                    )
                time.sleep(0.2)
                if window.evaluate_js(
                    "document.body.innerText.includes('Ready for your first check') && !!document.querySelector('.aMain .launcher')"
                ):
                    if not window.evaluate_js(
                        "window.netPulseNotificationReady && !!document.querySelector('button.primary:enabled')"
                    ):
                        continue
                    if not window.evaluate_js(
                        "document.querySelector('input[aria-label=Hostname]').value==='example.com'"
                    ):
                        failures.append("Run check has no default target")
                        return
                    if live:
                        window.evaluate_js(
                            "document.querySelector('button.primary').click()"
                        )
                        for _ in range(130):
                            time.sleep(0.2)
                            message = window.evaluate_js(
                                "document.querySelector('[role=alert]')?.innerText || ''"
                            )
                            if message:
                                failures.append(message)
                                return
                            window.evaluate_js(
                                "if(!document.querySelector('dialog') && !document.querySelector('progress')) "
                                "Array.from(document.querySelectorAll('.aBar button')).find(b=>b.innerText==='Full evidence')?.click()"
                            )
                            if window.evaluate_js(
                                "document.querySelector('.targetName .badge')?.textContent==='complete' && !!document.querySelector('tbody tr') && !!document.querySelector('.lanPanel') && !!document.querySelector('.certRow')"
                            ):
                                ready.set()
                                return
                        failures.append("Run check failed to complete.")
                        return
                    ready.set()
                    break
        finally:
            window.destroy()

    with tempfile.TemporaryDirectory() as folder:
        launch(Path(folder), check, monitoring=live)
        if live and ready.is_set():
            import sqlite3
            from contextlib import closing

            with closing(sqlite3.connect(Path(folder) / "history.sqlite")) as db:
                if (
                    db.execute(
                        "SELECT COUNT(*) FROM run WHERE state='complete' AND mode='quick'"
                    ).fetchone()[0]
                    != 1
                ):
                    raise RuntimeError("No completed check in SQLite")
                result = db.execute(
                    "SELECT method,outcome FROM observation ORDER BY seq"
                ).fetchall()
                if not {
                    "dns",
                    "icmp",
                    "https",
                    "local_start",
                    "local_route",
                    "local_end",
                }.issubset({r[0] for r in result}):
                    raise RuntimeError(f"Missing probe phases: {result}")
    if failures:
        raise RuntimeError(failures[0])
    if not ready.is_set():
        raise RuntimeError("Embedded UI did not finish connecting to FastAPI")


if __name__ == "__main__":
    base = (
        Path(sys.executable if getattr(sys, "frozen", False) else __file__)
        .resolve()
        .parent
    )
    try:
        if sys.argv[1:] in (["--self-test"], ["--live-test"]):
            verify(live="--live-test" in sys.argv)
        else:
            launch(base / "data")
    except (
        OSError,
        RuntimeError,
        ImportError,
        sqlite3.Error,
        webview.errors.WebViewException,
    ) as exc:
        try:
            supportlog.configure(base / "data")
            supportlog.event("error", "startup_failed", error=type(exc).__name__)
        except Exception:  # noqa: BLE001
            pass
        if "--self-test" in sys.argv or "--live-test" in sys.argv:
            (base / "self-test.log").write_text(traceback.format_exc(), encoding="utf8")
            sys.exit(1)
        ctypes.windll.user32.MessageBoxW(0, str(exc), "NetPulse startup error", 16)
        sys.exit(1)
