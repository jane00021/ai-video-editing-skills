"""Optional headless UI smoke test; does not assert visual fidelity or listening."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import urllib.parse


def main():
    from playwright.sync_api import sync_playwright
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--project", required=True)
    p.add_argument("--group", required=True)
    args = p.parse_args()
    root = Path(args.project).resolve()
    packet = json.loads((root / "groups" / args.group / "latest-check.json").read_text(encoding="utf-8"))
    report_folder = Path(packet["review"]).parent
    server = subprocess.Popen([sys.executable, str(Path(__file__).with_name("coach.py")), "serve",
                               "--project", str(root), "--port", "0"], stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, text=True, encoding="utf-8")
    try:
        line = server.stdout.readline().strip()
        if "http://" not in line:
            raise RuntimeError("Local server failed: " + line)
        base = "http://" + line.split("http://", 1)[1]
        relative = Path(packet["comparison"]).relative_to(root).as_posix()
        url = base + urllib.parse.quote(relative)
        results = []
        errors = []
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            try:
                page = browser.new_page(viewport={"width": 1200, "height": 900})
                page.on("pageerror", lambda err: errors.append(str(err)))
                page.goto(url)
                page.wait_for_function("[r,c].every(v=>v.readyState>=2 && v.videoWidth>0)")
                results.append("both actual video streams decoded")
                page.locator("#restart").click()
                page.wait_for_function("r.currentTime>.15 && c.currentTime>.15 && !r.paused && !c.paused")
                page.locator("#play").click()
                page.wait_for_function("r.paused && c.paused")
                results.append("paired play and pause")
                page.locator("#half").click()
                assert page.evaluate("r.playbackRate===.5 && c.playbackRate===.5")
                page.locator("#normal").click()
                assert page.evaluate("r.playbackRate===1 && c.playbackRate===1")
                results.append("half and normal playback rates")
                # Choose an actual interior reference timestamp; the tiny fixture is one second.
                values = packet["technical"]["reference_media"]["pts"]
                local = [t-values[0] for t in values]
                index = max(1, min(len(local)-3, len(local)//2))
                t = local[index]
                page.evaluate("t=>{const e=document.getElementById('seek');e.value=t;e.dispatchEvent(new Event('input'))}", t)
                page.wait_for_function("t=>!r.seeking&&!c.seeking&&Math.abs(r.currentTime-t)<.002&&Math.abs(c.currentTime-t)<.002", arg=t)
                results.append("shared absolute-time seek")
                page.locator("#next").click()
                page.wait_for_function("t=>!r.seeking&&Math.abs(r.currentTime-t)<.002", arg=local[index+1])
                page.locator("#prev").click()
                page.wait_for_function("t=>!r.seeking&&Math.abs(r.currentTime-t)<.002", arg=t)
                results.append("next and previous reference-frame controls")
                page.locator("#audio").check()
                assert page.evaluate("r.muted===false && c.muted===true")
                results.append("reference audio switch; audibility not evaluated")
                assert not errors, errors
                page.screenshot(path=str(report_folder / "browser-smoke.png"), full_page=True)
                results.append("no page JavaScript exceptions")
            finally:
                browser.close()
        report = {"tests": results, "errors": errors, "scope": "automated UI behavior, not visual/audio quality or model behavior"}
        (report_folder / "browser-smoke.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(report, ensure_ascii=False, indent=2))
    finally:
        server.terminate()
        server.communicate(timeout=10)


if __name__ == "__main__":
    main()
