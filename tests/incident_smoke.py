"""Verify incident displays offline in a disposable Windows WebView2 session."""

import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from desktop import launch
from netpulse import watch

passed = []


async def offline(host):
    return {"failure": "DNS lookup failed"}


def exercise(window):
    def wait(expression):
        for _ in range(120):
            if window.evaluate_js(expression):
                return
            time.sleep(0.2)
        raise AssertionError(expression)

    try:
        wait("!!document.querySelector('.ccMap')")

        def click(text):
            expr = f"Array.from(document.querySelectorAll('button')).find(b=>b.innerText.trim()==='{text}'&&!b.disabled)"
            wait("!!" + expr)
            window.evaluate_js(expr + ".click()")

        def open_view(num):
            window.evaluate_js("document.querySelector('.allViews').click()")
            expr = f"Array.from(document.querySelectorAll('.aDirectory button')).find(b=>Number(b.querySelector('small').innerText)==={num})"
            wait("!!" + expr)
            window.evaluate_js(expr + ".click()")

        open_view(33)
        wait("document.querySelectorAll('.aTable tbody tr').length>=2")
        wait("document.querySelector('.aNotes').innerText.includes('Several names')")
        assert "configured DNS servers" in window.evaluate_js("document.body.innerText")
        open_view(34)
        wait(
            "Array.from(document.querySelectorAll('tbody tr')).some(r=>r.cells[2].innerText==='2')"
        )
        passed.append(True)
    finally:
        window.destroy()


with tempfile.TemporaryDirectory() as folder:
    root = Path(folder)
    w = watch.Watch(root / "monitoring.sqlite")
    stamp = watch.now()
    for i, failed in enumerate([True, True, False, False, True]):
        with patch.object(watch, "now", return_value=stamp - (5 - i) * 60000):
            for host in w.targets():
                w.record(
                    {"failure": "DNS lookup failed"} if failed else {"status": 200},
                    host,
                )
    w.db.close()
    with patch.object(watch, "check", offline):
        launch(root, exercise)
    assert passed
    assert "Several names" in (root / "NetPulse-management.html").read_text(
        encoding="utf8"
    )
    print("Shared incident, evidence, recurrence and management report verified")
