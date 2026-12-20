"""Offline Windows workflow with the real API, store and WebView."""

import asyncio
import ctypes
import inspect
import json
import os
import sys
import tempfile
import threading
import time
from ctypes import wintypes
from functools import partial
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import desktop
from netpulse import watch

passed = []


async def probe(host, ctx, emit):
    await asyncio.sleep(0.8)
    emit("dns", "observed", answers=["192.0.2.1"], duration=3200)
    emit("icmp", "timeout", family=4, ip="192.0.2.1", attempt=1, reason="no_reply")
    emit(
        "https",
        "observed",
        family=4,
        ip="192.0.2.1",
        status=503,
        request="HEAD /",
        tls_verified=True,
        proxy="direct",
        ttfb_us=845070,
    )


def verify_exports(window):
    # Only confirm dialogs from this disposable process, with an isolated destination.
    user = ctypes.WinDLL("user32")
    user.GetDlgItem.restype = wintypes.HWND
    user.GetDlgItem.argtypes = [wintypes.HWND, ctypes.c_int]
    destination = root / "exports"
    destination.mkdir()
    original = window.create_file_dialog

    def picker(*args, **kwargs):
        kwargs["directory"] = str(destination)
        return original(*args, **kwargs)

    bridge = window._js_api.save_report
    token = inspect.getclosurevars(bridge).nonlocals["token"]

    def confirm(cancel):
        @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def visit(hwnd, _):
            pid = wintypes.DWORD()
            h = wintypes.HWND(hwnd)
            user.GetWindowThreadProcessId(h, ctypes.byref(pid))
            if pid.value != os.getpid() or not user.IsWindowVisible(h):
                return True
            name = ctypes.create_unicode_buffer(64)
            user.GetClassNameW(h, name, 64)
            if (
                name.value == "#32770"
                and user.GetDlgItem(h, 1)
                and user.GetDlgItem(h, 2)
            ):
                time.sleep(0.35)
                user.PostMessageW(h, 0x111, 2 if cancel else 1, 0)
                return False
            return True

        for _ in range(120):
            if not user.EnumWindows(visit, 0):
                return
            time.sleep(0.1)

    with patch.object(window, "create_file_dialog", picker):
        for ext in ("cancel", "json", "txt", "html"):
            worker = threading.Thread(
                target=confirm, args=(ext == "cancel",), daemon=True
            )
            worker.start()
            if ext in ("cancel", "json"):
                window.run_js(
                    "Array.from(document.querySelectorAll('.aBar button')).find(el=>el.innerText==='Export JSON').click()"
                )
                worker.join(14)
                for _ in range(60):
                    if list(destination.glob("NetPulse-*.json")):
                        break
                    time.sleep(0.05)
                if ext == "cancel":
                    assert not list(destination.glob("NetPulse-*.json"))
                    continue
                path = next(destination.glob("NetPulse-*.json"))
                data = json.loads(path.read_text(encoding="utf8"))
                assert data["hostname"] == "shift.test" and data["observation"]
                key = data["id"]
                assert path.name == desktop.export_name(data, key, "json")
                assert "shift.test-" in path.name and f"-{data['mode']}-" in path.name
            else:
                assert bridge(
                    "management" if ext == "html" else key, token, ext == "txt"
                )
                worker.join(2)
                text = next(destination.glob("NetPulse-*." + ext)).read_text(
                    encoding="utf8"
                )
                assert ("shift.test" if ext == "txt" else "<html") in text
                assert token not in text and "/incident" not in text
            print("Native save", ext, flush=True)


def exercise(window):
    js = window.evaluate_js

    def wait(q):
        for _ in range(120):
            if js(q):
                return
            time.sleep(0.1)
        raise AssertionError((q, js("document.body.innerText.slice(0,360)")))

    def click(css):
        wait(f"!!document.querySelector('{css}')")
        js(f"document.querySelector('{css}').click()")

    try:
        click(".newCheck:enabled")
        wait("!!document.querySelector('dialog[open]')")
        js(
            """(()=>{const el=document.querySelector('.hostField input');Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(el,'https://shift.test/incident');el.dispatchEvent(new Event('input',{bubbles:true}))})()"""
        )
        click("dialog button[type=submit]")
        wait("document.body.innerText.includes('Stop check')")
        wait("!!document.querySelector('.aOverview')")
        wait(
            "document.body.innerText.includes('shift.test')&&document.body.innerText.includes('503')&&document.body.innerText.includes('Ping / ICMP')"
        )
        assert not js("!!document.querySelector('.firstByte i')")
        click(".pingSummary button")
        wait("document.body.innerText.includes('No timed replies')")
        click(".sectionNav button")
        wait("!!document.querySelector('.aOverview')")
        js(
            "Array.from(document.querySelectorAll('.aBar button')).find(el=>el.innerText==='History').click()"
        )
        wait("document.querySelector('.aTable')?.innerText.includes('shift.test')")
        click(".aTable tbody button")
        wait("!!document.querySelector('.aOverview')")
        verify_exports(window)

        def button(name):
            selector = f"Array.from(document.querySelectorAll('button')).find(b=>b.innerText.trim()==={json.dumps(name)} && !b.disabled)"
            wait("!!" + selector)
            js(selector + ".click()")

        button("Command center")
        button("Targets")
        wait("!!document.querySelector('input[name=capacity]')")
        js("document.querySelector('input[name=capacity]').value='12'")
        button("Save limit")
        wait("document.body.innerText.includes('of 12 sites')")
        button("Make primary")
        wait(
            "document.querySelector('.aTable tbody tr')?.innerText.includes('example.org')"
        )
        button("Remove")
        wait("document.querySelectorAll('.aTable tbody tr').length===1")
        button("Remove")
        wait("document.body.innerText.includes('The first site you add')")
        button("Command center")
        wait("!!document.querySelector('.emptyMonitors')")
        click(".emptyMonitors .newCheck")
        wait("!!document.querySelector('dialog[open]')")
        button("Cancel")
        button("Manage targets")
        wait("!!document.querySelector('input[aria-label=\"Website hostname\"]')")
        js(
            """(()=>{const el=document.querySelector('input[aria-label="Website hostname"]');Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(el,'new.test');el.dispatchEvent(new Event('input',{bubbles:true}))})()"""
        )
        button("Add site")
        wait(
            "document.querySelector('.aTable tbody tr')?.innerText.includes('new.test')"
        )
        print("Native promotion, removal, idle mode and adding a site passed")
        passed.append(True)
    finally:
        window.destroy()


async def offline(host):
    return {"failure": "DNS lookup failed"}


with tempfile.TemporaryDirectory() as folder:
    root = Path(folder)
    with (
        patch.object(desktop, "application", partial(desktop.application, probe=probe)),
        patch.object(watch, "check", offline),
    ):
        desktop.launch(root, exercise)
    assert passed
    print("Native synthetic check, ping, history and reopen verified")
