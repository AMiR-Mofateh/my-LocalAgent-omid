"""Drive headless Edge/Chrome through the DevTools protocol to test the UI and take screenshots.

Usage: python tests/ui_snap.py steps.json
steps.json: [{"nav": "http://127.0.0.1:8765/"}, {"wait": 2}, {"eval": "document.title"}, {"shot": "docs/x.png"}]
"""
import base64
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import websocket

BROWSERS = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
]
PORT = 9333


def main() -> None:
    steps = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    browser = next(path for path in BROWSERS if Path(path).exists())
    profile = Path(__file__).resolve().parent.parent / "data" / "ui-test-profile"
    extra = os.environ.get("UI_SNAP_EXTRA_ARGS", "").split("|") if os.environ.get("UI_SNAP_EXTRA_ARGS") else []
    process = subprocess.Popen([
        browser, "--headless=new", f"--remote-debugging-port={PORT}", f"--user-data-dir={profile}",
        "--no-proxy-server", "--hide-scrollbars", "--window-size=1440,900", "--disable-extensions", *extra, "about:blank",
    ])
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        for _ in range(50):
            try:
                targets = json.loads(opener.open(f"http://127.0.0.1:{PORT}/json/list", timeout=2).read())
                page = next(t for t in targets if t["type"] == "page")
                break
            except Exception:
                time.sleep(0.2)
        socket = websocket.create_connection(page["webSocketDebuggerUrl"], timeout=120, suppress_origin=True)
        counter = {"id": 0}
        console: list[str] = []

        def call(method: str, **params):
            counter["id"] += 1
            socket.send(json.dumps({"id": counter["id"], "method": method, "params": params}))
            while True:
                message = json.loads(socket.recv())
                if message.get("method") == "Runtime.exceptionThrown":
                    console.append("EXCEPTION " + json.dumps(message["params"]["exceptionDetails"])[:400])
                elif message.get("method") == "Runtime.consoleAPICalled" and message["params"]["type"] in ("error", "warning"):
                    console.append("CONSOLE " + " ".join(str(a.get("value", a.get("description", ""))) for a in message["params"]["args"])[:400])
                if message.get("id") == counter["id"]:
                    return message.get("result", {})

        call("Runtime.enable")
        call("Page.enable")
        call("Emulation.setDeviceMetricsOverride", width=1440, height=900, deviceScaleFactor=1, mobile=False)
        for step in steps:
            if "nav" in step:
                call("Page.navigate", url=step["nav"])
                time.sleep(step.get("settle", 2.5))
            if "wait" in step:
                time.sleep(step["wait"])
            if "eval" in step:
                result = call("Runtime.evaluate", expression=step["eval"], awaitPromise=True, returnByValue=True)
                value = result.get("result", {}).get("value")
                print("eval:", json.dumps(value, ensure_ascii=False)[:2000] if value is not None else result)
            if "until" in step:  # poll a JS expression until truthy
                deadline = time.time() + step.get("timeout", 120)
                while time.time() < deadline:
                    result = call("Runtime.evaluate", expression=step["until"], returnByValue=True)
                    if result.get("result", {}).get("value"):
                        break
                    time.sleep(0.5)
                else:
                    print("until: timed out:", step["until"])
            if "shot" in step:
                data = call("Page.captureScreenshot", format="png")["data"]
                out = Path(step["shot"])
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(base64.b64decode(data))
                print("screenshot:", out)
        for line in console:
            print(line)
        socket.close()
    finally:
        process.terminate()


if __name__ == "__main__":
    main()
