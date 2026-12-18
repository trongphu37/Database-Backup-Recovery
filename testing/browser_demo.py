"""Optional Chrome smoke test. All browser requests go to a private Flask test client."""
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

from backend import dashboard
from recovery.demo import demo_config, private_server


def browser_checks(pw, output):
    client = dashboard.app.test_client()
    base = "http://127.0.0.1:8765"
    browser = pw.chromium.launch(channel="chrome")
    page = browser.new_page(viewport={"width": 1366, "height": 900}, color_scheme="light")
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))

    def local_request(route):
        request = route.request
        assert request.url.startswith(base + "/")
        result = client.open(urlsplit(request.url).path, base_url=base, method=request.method,
                             headers=request.headers, data=request.post_data_buffer)
        try:
            route.fulfill(status=result.status_code, content_type=result.content_type,
                          body=result.get_data())
        finally:
            result.close()

    page.route("**/*", local_request)

    def capture(name):
        if output:
            page.screenshot(path=output / (name + ".png"), full_page=True)

    def wait_ready():
        page.wait_for_selector("#message:not(.busy)")
        assert not page.locator("#message.bad").count(), page.locator("#message").inner_text()

    def run(action):
        with page.expect_response("**/api/" + action):
            page.locator("[data-action=" + action + "]").click()
            if action != "backup":
                page.locator("#yes").click()
        wait_ready()

    def theme(value):
        page.locator(".theme label:has([value=" + value + "])").click()

    def check_widths():
        for w in [1440, 1101, 921, 920, 820, 691, 640, 490, 390, 320]:
            page.set_viewport_size({"width": w, "height": 900})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), w
        page.set_viewport_size({"width": 1366, "height": 900})

    page.goto(base + "/")
    wait_ready()
    assert page.locator("input[value=system]").is_checked()
    page.emulate_media(color_scheme="dark")
    page.wait_for_selector("html[data-theme=dark]")
    theme("light")
    page.reload()
    wait_ready()
    assert page.locator("html[data-theme=light]").count()
    theme("dark")
    page.emulate_media(color_scheme="light")
    page.reload()
    wait_ready()
    assert page.locator("html[data-theme=dark]").count()
    run("backup")
    run("restore")
    check_widths()
    capture("verified-dark")
    for case, expected in [("delete", "75,004"), ("update", "313,353.00"),
                           ("table", "35,005"), ("database", "0 of 5")]:
        run(case)
        assert not page.locator("#compare").is_visible()
        if case == "update":
            capture("incident-dark")
        run("restore")
        page.locator("#compare").click()
        assert expected in page.locator("#metrics").inner_text()
        assert "5 of 5" in page.locator("#metrics").inner_text()
        if case == "update":
            capture("compare-dark")
            comparison = page.locator("#comparison")
            page.set_viewport_size({"width": 320, "height": 720})
            assert comparison.evaluate("el => el.scrollWidth <= el.clientWidth")
            page.set_viewport_size({"width": 1366, "height": 900})
        page.keyboard.press("Escape")
        print(case, "comparison passed")
    page.locator('nav a[href="#pitr"]').click()
    run("pitr")
    assert "26 units" in page.locator("#timeline li:last-child").inner_text()
    check_widths()
    page.locator('nav a[href="#activity"]').click()
    page.reload()
    wait_ready()
    for option, count in [("all", 11), ("backup", 1), ("pitr", 1), ("failed", 0),
                          ("simulation", 4), ("restore", 5)]:
        page.select_option("#filter", option)
        assert page.locator("#runs tr").count() == count, option
    assert page.locator("#runs .link").count() == 5
    check_widths()
    capture("activity-dark")
    theme("light")
    page.locator("#runs .link").first.click()
    assert "0 of 5" in page.locator("#metrics").inner_text()
    capture("compare-light")
    page.keyboard.press("Escape")
    theme("system")
    assert page.locator("html[data-theme=light]").count()
    assert not errors, errors
    browser.close()
    print("Theme changes, persistence, history filters and responsive layouts passed.")


if __name__ == "__main__":
    config = demo_config()
    with TemporaryDirectory() as tmp, private_server(config) as datadir:
        config.backup_dir = Path(tmp)
        dashboard.configure(config, datadir)
        with sync_playwright() as playwright:
            browser_checks(playwright, Path(sys.argv[1]) if len(sys.argv) > 1 else None)
