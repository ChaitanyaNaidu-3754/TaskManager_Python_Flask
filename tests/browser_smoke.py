"""Optional browser smoke test; requires Playwright and Chromium."""
import tempfile
import threading
from pathlib import Path
import sys

from playwright.sync_api import sync_playwright, expect
from werkzeug.serving import make_server

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import create_app


def main():
    with tempfile.TemporaryDirectory() as temp:
        app = create_app({"DATABASE": str(Path(temp) / "browser.sqlite")})
        server = make_server("127.0.0.1", 0, app)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            with sync_playwright() as p:
                import os
                chromium = os.environ.get("CHROMIUM_PATH")
                launch_options = {"executable_path": chromium} if chromium else {}
                browser = p.chromium.launch(**launch_options)
                page = browser.new_page(viewport={"width": 1280, "height": 800})
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.goto(f"http://127.0.0.1:{server.server_port}/")
                expect(page.locator("#empty-title")).to_have_text("No tasks yet")
                page.locator("#title").fill("Review synthetic notes")
                page.get_by_role("button", name="+ Add task").click()
                expect(page.locator("#total")).to_have_text("1")
                expect(page.get_by_text("Review synthetic notes")).to_be_visible()
                page.get_by_label("Status for task 1").select_option("completed")
                expect(page.locator("#completed")).to_have_text("1")
                page.get_by_role("button", name="Pending", exact=True).click()
                expect(page.locator("#empty-title")).to_have_text("No matching tasks")
                page.get_by_role("button", name="Completed", exact=True).click()
                expect(page.get_by_text("Review synthetic notes")).to_be_visible()
                page.locator("#search").fill("unmatched")
                expect(page.locator("#empty-title")).to_have_text("No matching tasks")
                page.locator("#search").fill("")
                page.reload()
                expect(page.locator("#completed")).to_have_text("1")
                expect(page.get_by_text("Review synthetic notes")).to_be_visible()
                page.set_viewport_size({"width": 390, "height": 844})
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "Mobile page overflows horizontally"
                page.once("dialog", lambda dialog: dialog.accept())
                page.get_by_role("button", name="Delete task 1").click()
                expect(page.locator("#total")).to_have_text("0")
                expect(page.locator("#empty-title")).to_have_text("No tasks yet")
                assert not errors, errors
                browser.close()
                print("PASS: dashboard create, status update, filtering, search, reload persistence, mobile width and delete")
        finally:
            server.shutdown()
            worker.join()


if __name__ == "__main__":
    main()
