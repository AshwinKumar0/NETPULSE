"""Hidden real WebView2 test. Uses a disposable database and one example.com check."""

import json
import logging
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from desktop import launch

passed = []
compare = "--compare" in sys.argv
mode = sys.argv[1] if len(sys.argv) > 1 else "quick"
assert mode in ("quick", "standard", "deep")


def exercise(window):
    def wait(find):
        for _ in range(450):
            try:
                if window.evaluate_js(find):
                    return
            except RuntimeError as exc:
                logging.getLogger(__name__).debug("Waiting for WebView: %s", exc)
            time.sleep(0.2)
        raise RuntimeError(
            f"Failed waiting for {find}: {window.evaluate_js('document.body.innerText')}"
        )

    try:
        wait("window.netPulseNotificationReady===true")

        def click(text):
            expr = f"Array.from(document.querySelectorAll('button')).find(b=>b.innerText.trim()==='{text}'&&!b.disabled)"
            wait("!!" + expr)
            window.evaluate_js(expr + ".click()")

        def open_view(num):
            window.evaluate_js("document.querySelector('.allViews').click()")
            expr = f"Array.from(document.querySelectorAll('.aDirectory button')).find(b=>Number(b.querySelector('small').innerText)==={num})"
            wait("!!" + expr)
            window.evaluate_js(expr + ".click()")

        wait("!!document.querySelector('.ccMap')")
        window.evaluate_js("document.querySelectorAll('.ccNav button')[1].click()")
        wait("!!document.querySelector('input')")
        wait("!!document.querySelector('select:enabled')")
        window.evaluate_js(
            "document.querySelector('select').value='"
            + mode
            + "'; document.querySelector('select').dispatchEvent(new Event('change',{bubbles:true}))"
        )
        wait("!!document.querySelector('button.primary:enabled')")
        assert (
            window.evaluate_js("document.querySelector('input').value") == "example.com"
        )

        def type_host(value):
            window.evaluate_js(
                """(function(){
              const el=document.querySelector('input');
              Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(el,"""
                + json.dumps(value)
                + """);
              el.dispatchEvent(new Event('input',{bubbles:true}));
            })()"""
            )

        if mode == "deep":
            wait(
                "document.querySelector('.referenceInput input')?.value==='example.org'"
            )
            type_host("example.org")
            wait(
                "document.querySelector('.referenceInput input')?.value==='example.com'"
            )
        type_host("")
        window.evaluate_js("document.querySelector('button.primary').click()")
        wait(
            "document.querySelector('[role=alert]')?.innerText.includes('Enter a hostname')"
        )
        assert (
            window.evaluate_js("document.activeElement.getAttribute('aria-label')")
            == "Hostname"
        )
        type_host("example.com")
        wait("!document.querySelector('[role=alert]')")
        if compare:
            wait("!!document.querySelector('.referenceInput input')")
            window.evaluate_js("""(function(){
                const el=document.querySelector('.referenceInput input');
                Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(el,'example.org');
                el.dispatchEvent(new Event('input',{bubbles:true}));
            })()""")
        wait("!!document.querySelector('button.primary:enabled')")
        window.evaluate_js("document.querySelector('button.primary').click()")
        wait("!!document.querySelector('.aOverview')")
        click("Full evidence")
        wait("document.querySelector('.targetName .badge')?.textContent==='complete'")
        wait("!!document.querySelector('tbody tr')")
        if compare:
            wait(
                "document.querySelector('.refPanel .headerRow')?.innerText.includes('example.org')"
            )
            wait("document.querySelectorAll('.refPanel .siteAnswer').length >= 4")
            wait("!document.querySelector('.rawEvidence').open")
            window.evaluate_js("document.querySelector('.rawEvidence summary').click()")
            wait("document.querySelector('.rawEvidence').open")
            wait(
                "document.querySelector('.refPanel .finalRow')?.innerText.includes('Final response')"
            )
            window.evaluate_js("document.querySelector('dialog').close()")
            open_view(11)
            wait("!!document.querySelector('.hostField input')")
            type_host("ignored.invalid")
            open_view(2)
            click("Full evidence")
            wait("!!document.querySelector('button.replay')")
            window.evaluate_js("document.querySelector('button.replay').click()")
            wait("document.body.innerText.includes('Stop check')")
            wait("!!document.querySelector('.aOverview')")
            click("Full evidence")
            wait(
                "document.querySelector('.targetName .badge')?.textContent==='complete'"
            )
            wait("document.body.innerText.includes('Historical baseline')")
            print(
                "Matched history:",
                window.evaluate_js("!!document.querySelector('.historyGrid')"),
            )
        print(
            "Network panel loaded",
            window.evaluate_js("!!document.querySelector('.geoPanel')"),
        )
        window.evaluate_js("document.querySelector('dialog').close()")
        open_view(37)
        wait("!!document.querySelector('.aTable tbody button')")
        window.evaluate_js("document.querySelector('.aTable tbody button').click()")
        click("Full evidence")
        path = Path(folder) / "report.json"
        window.create_file_dialog = lambda *args, **kwargs: str(path)
        wait("!!document.querySelector('.targetName')")
        window.evaluate_js(
            "Array.from(document.querySelectorAll('button')).find(el=>el.textContent.includes('Export JSON')).click()"
        )
        wait("document.body.innerText.includes('JSON saved locally')")
        report = json.loads(path.read_text(encoding="utf8"))
        assert report["hostname"] == "example.com"
        assert report["state"] == "complete"
        assert report["mode"] == mode
        assert report["network"]["paths"]
        assert report["local"]["paths"]
        wait("document.querySelectorAll('.lanPanel').length===1")
        window.evaluate_js("document.querySelector('.lanPanel summary').click()")
        wait("document.querySelector('.lanPanel details').open")
        wait("!!document.querySelector('.lanDevice')")
        assert not report["network"]["verification"]
        wait("document.querySelectorAll('.geoPanel').length===1")
        wait("!!document.querySelector('.mapCanvas [role=button]')")
        path = Path(folder) / "support.txt"
        window.evaluate_js("document.querySelector('.geoHeading button').click()")
        wait("document.body.innerText.includes('ISP report saved locally')")
        assert "NetPulse network support report" in path.read_text(encoding="utf8")
        assert "Local connection" in path.read_text(encoding="utf8")
        if compare and mode == "deep":
            assert any(r["method"] == "reference_icmp" for r in report["observation"])
            wait("!!document.querySelector('.pathAdvice')")
            wait("!!document.querySelector('.speedPanel')")
            speed = next(r for r in report["observation"] if r["method"] == "speed")
            print("Speed result", speed["outcome"], speed["detail"].get("reason"))
            assert "Speed sample" in path.read_text(encoding="utf8")
            assert "confidence" in path.read_text(encoding="utf8")
            if window.evaluate_js(
                "!!document.querySelector('.routeChart button:enabled')"
            ):
                window.evaluate_js(
                    "document.querySelector('.routeChart button:enabled').click()"
                )
                wait("!!document.querySelector('.mapDetail')")
            assert any(r["method"] == "reference_route" for r in report["observation"])
        assert any(r["method"] == "dns" for r in report["observation"])
        if mode != "quick":
            assert any(r["method"] == "dns_record" for r in report["observation"])
            assert report["icmp_summary"]
        if compare:
            assert report["context"]["comparisons"]
            assert report["reference_comparison"][0]["reference_id"]
            assert report["reference_comparison"][0]["target_final"]["status"]
            assert report["reference_comparison"][0]["reference_final"]["status"]
            assert any(r["method"] == "reference_https" for r in report["observation"])
            print(
                "Reference outcome",
                [
                    r["outcome"]
                    for r in report["observation"]
                    if r["method"] == "reference_https"
                ],
            )
        wait("document.querySelectorAll('.identityPanel').length===2")
        wait("!!document.querySelector('.certRow summary')")
        assert any(
            r["detail"].get("certificate")
            for r in report["observation"]
            if r["method"] == "https"
        )
        if mode == "deep":
            assert {"SOA", "NS", "CAA", "HTTPS"}.issubset(
                {o["detail"].get("record_type") for o in report["observation"]}
            )
            assert any(
                r["method"] == "tls" and r["detail"].get("version_name")
                for r in report["observation"]
            )
            assert any(r["method"] == "route" for r in report["observation"])
            assert window.evaluate_js(
                "document.body.innerText.includes('Network path')"
            )
        window.evaluate_js("document.querySelector('dialog').close()")
        open_view(48)
        wait("!!document.querySelector('.watchGraph circle')")
        for metric in ["DNS", "Ping", "Loss", "HTTPS"]:
            click(metric)
            wait(
                f"document.querySelector('.watchGraph').classList.contains('{ {'DNS': 'dns', 'Ping': 'ping', 'Loss': 'loss', 'HTTPS': 'web'}[metric]}')"
            )
        click("Pause")
        wait("document.querySelector('.aBar').innerText.includes('Resume')")
        click("7 days")
        wait("document.querySelector('.aStats').innerText.includes('168 h')")
        click("Resume")
        wait("document.querySelector('.aBar').innerText.includes('Pause')")
        open_view(9)
        wait("!!document.querySelector('.aTable tbody tr')")
        path = Path(folder) / "management.html"
        click("Save HTML")
        wait("document.body.innerText.includes('Management report saved locally')")
        assert "Network health report" in path.read_text(encoding="utf8")
        assert (Path(folder) / "NetPulse-management.html").exists()
        print("NOC, graphs, management reports and pause/resume verified")
        passed.append(True)
    except Exception:
        logging.getLogger(__name__).exception("Embedded test failed")
    finally:
        window.destroy()


with tempfile.TemporaryDirectory() as folder:
    launch(Path(folder), exercise)
    assert passed
    db = sqlite3.connect(Path(folder) / "history.sqlite")
    print(db.execute("SELECT method,outcome FROM observation").fetchall())
    assert db.execute("SELECT count(*) FROM run").fetchone()[0] == (2 if compare else 1)
    db.close()
