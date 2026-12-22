"""
Capture real workspace user route screenshot with Playwright.
============================================================
Navigates to: /app/designs/archi_35x65_modern_con_e0f863
Saves to: output/preview/render_v4/workspace_real_e0f863_ground.png
Dumps browser console logs verbatim.
"""

import os
import sys
import time
import threading
import http.server
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))
FRONTEND_DIST = ROOT_DIR / "frontend" / "dist"

class SPAHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(FRONTEND_DIST), **kwargs)

    def do_GET(self):
        if self.path.startswith("/api/"):
            import urllib.request
            try:
                url = f"http://127.0.0.1:8000{self.path}"
                with urllib.request.urlopen(url, timeout=5) as resp:
                    data = resp.read()
                    self.send_response(resp.status)
                    for k, v in resp.headers.items():
                        self.send_header(k, v)
                    self.end_headers()
                    self.wfile.write(data)
                    return
            except Exception as e:
                self.send_response(500)
                self.end_headers()
                self.wfile.write(str(e).encode('utf-8'))
                return

        path_without_query = self.path.split("?")[0]
        local_path = FRONTEND_DIST / path_without_query.lstrip("/")
        if not local_path.exists() and not path_without_query.startswith("/assets"):
            self.path = "/index.html"
        return super().do_GET()

    def do_POST(self):
        if self.path.startswith("/api/"):
            import urllib.request
            content_len = int(self.headers.get("Content-Length", 0))
            post_body = self.rfile.read(content_len) if content_len > 0 else b""
            try:
                url = f"http://127.0.0.1:8000{self.path}"
                req = urllib.request.Request(url, data=post_body, headers={"Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=5) as resp:
                    data = resp.read()
                    self.send_response(resp.status)
                    for k, v in resp.headers.items():
                        self.send_header(k, v)
                    self.end_headers()
                    self.wfile.write(data)
                    return
            except Exception as e:
                self.send_response(500)
                self.end_headers()
                self.wfile.write(str(e).encode('utf-8'))
                return
        self.send_response(404)
        self.end_headers()

def main():
    print("Starting background backend and SPA servers...")
    from api_server import ArchitecturalRequestHandler
    backend_server = http.server.HTTPServer(("127.0.0.1", 8000), ArchitecturalRequestHandler)
    b_thread = threading.Thread(target=backend_server.serve_forever, daemon=True)
    b_thread.start()

    frontend_server = http.server.HTTPServer(("127.0.0.1", 5173), SPAHandler)
    f_thread = threading.Thread(target=frontend_server.serve_forever, daemon=True)
    f_thread.start()

    time.sleep(1.5)

    out_png = ROOT_DIR / "output" / "preview" / "render_v4" / "workspace_real_e0f863_ground.png"
    out_png.parent.mkdir(parents=True, exist_ok=True)

    console_logs = []

    print("Launching Playwright...")
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1600, "height": 1000})
        page = context.new_page()

        page.on("console", lambda msg: console_logs.append(f"[{msg.type}] {msg.text}"))

        target_url = "http://127.0.0.1:5173/app/designs/archi_35x65_modern_con_e0f863"
        print(f"Navigating to real user route: {target_url} ...")
        page.goto(target_url, wait_until="networkidle")

        print(f"Current page URL: {page.url}")
        print(f"Current page title: {page.title()}")

        time.sleep(3.0)
        body_text = page.inner_text('body')
        print(f"Body inner text snippet:\n{body_text[:400]}")

        page.screenshot(path=str(out_png))
        print(f"\nScreenshot captured to: {out_png}")
        browser.close()

    print("\n--- BROWSER CONSOLE LOGS ---")
    if console_logs:
        for log in console_logs:
            print(log)
    else:
        print("(No console warnings or errors emitted)")

    backend_server.shutdown()
    frontend_server.shutdown()

if __name__ == "__main__":
    main()
