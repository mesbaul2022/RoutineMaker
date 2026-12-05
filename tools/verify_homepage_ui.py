import argparse
import os
import socket
import subprocess
import sys
import time
import urllib.request
from playwright.sync_api import sync_playwright


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _wait_ready(url: str, timeout: float = 20.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as resp:
                if resp.status == 200:
                    return
        except Exception:
            time.sleep(0.25)
    raise TimeoutError(f"Server did not become ready at {url}")


def run(base_url: str | None = None):
    os.makedirs("screenshots", exist_ok=True)
    proc = None
    if not base_url:
        port = _find_free_port()
        base_url = f"http://127.0.0.1:{port}"
        proc = subprocess.Popen(
            [sys.executable, "run_app.py", "--host", "127.0.0.1", "--port", str(port)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        _wait_ready(f"{base_url}/api/batches")

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1440, "height": 900})
            page = context.new_page()

            console_errors = []
            page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
            page.on("pageerror", lambda err: console_errors.append(str(err)))

            print(f"1. Opening {base_url} ...")
            page.goto(base_url, wait_until="networkidle")
            time.sleep(0.8)

            # Verify WelcomePage renders initially and main header/container are hidden
            assert "welcome-active" in (page.locator("body").get_attribute("class") or ""), "body should start with welcome-active"
            assert page.locator("#welcome-page").is_visible(), "#welcome-page should be visible initially"
            assert not page.locator(".app-header").is_visible(), ".app-header should be hidden on WelcomePage"
            assert not page.locator("main.container").is_visible(), "main.container should be hidden on WelcomePage"

            title_text = page.locator(".welcome-title").inner_text().strip()
            assert title_text == "RoutineMaker", f"Expected 'RoutineMaker', got {title_text!r}"
            start_btn = page.locator("#btn-welcome-start")
            assert start_btn.is_visible(), "Start button should be visible"
            assert start_btn.inner_text().strip() == "Start", f"Expected 'Start', got {start_btn.inner_text().strip()!r}"

            about_heading = page.locator(".welcome-about-heading").inner_text().strip()
            assert "about" in about_heading.lower(), f"Expected 'About' heading, got {about_heading!r}"
            about_text = page.locator("#welcome-about").inner_text()
            for expected in [
                "Waliul Islam Sumon",
                "Lecturer, KUET",
                "waliul@cse.kuet.ac.bd",
                "Md. Safiul Islam",
                "mdsafiulislam391@gmail.com",
                "Md. Mesbaul Islam",
                "mesbaulislam778@gmail.com",
                "KUET",
            ]:
                assert expected in about_text, f"Missing {expected!r} in WelcomePage About section"
            assert "📧" not in about_text, "Blur-prone email emoji should not appear in WelcomePage About"

            email_links = page.locator("#welcome-about a.welcome-person-email")
            assert email_links.count() == 3, f"Expected 3 email links, got {email_links.count()}"
            expected_emails = [
                "waliul@cse.kuet.ac.bd",
                "mdsafiulislam391@gmail.com",
                "mesbaulislam778@gmail.com",
            ]
            for idx, email in enumerate(expected_emails):
                link = email_links.nth(idx)
                href = link.get_attribute("href") or ""
                assert href == f"https://mail.google.com/mail/?view=cm&fs=1&to={email}", f"Unexpected Gmail href: {href}"
                assert (link.get_attribute("target") or "") == "_blank", "Gmail links should open in a new tab"
                assert link.locator("svg.welcome-mail-icon").count() == 1, "Each email link should have a crisp SVG mail icon"

            # Verify no vertical overflow at 1440x900 desktop
            fits_1440 = page.evaluate("document.documentElement.scrollHeight <= window.innerHeight + 2")
            assert fits_1440, "WelcomePage should fit cleanly above the fold on 1440x900"
            page.screenshot(path="screenshots/welcome_01_desktop.png")

            # Also check 1280x720 laptop viewport
            page.set_viewport_size({"width": 1280, "height": 720})
            time.sleep(0.2)
            page.screenshot(path="screenshots/welcome_02_laptop.png")

            # Also check 390x844 mobile viewport (no horizontal overflow)
            page.set_viewport_size({"width": 390, "height": 844})
            time.sleep(0.2)
            no_h_overflow = page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
            assert no_h_overflow, "WelcomePage should have no horizontal overflow on 390px mobile"
            page.screenshot(path="screenshots/welcome_03_mobile.png", full_page=True)

            # Back to desktop 1440x900 and click Start -> enters present Homepage
            page.set_viewport_size({"width": 1440, "height": 900})
            time.sleep(0.2)
            start_btn.click()
            time.sleep(0.5)

            assert "welcome-active" not in (page.locator("body").get_attribute("class") or ""), "welcome-active should be removed after clicking Start"
            assert not page.locator("#welcome-page").is_visible(), "#welcome-page should hide after clicking Start"
            assert page.locator(".app-header").is_visible(), ".app-header should appear on Homepage"
            assert page.locator("#tab-home").is_visible(), "#tab-home should be visible on Homepage"
            assert "active" in (page.locator("#nav-home").get_attribute("class") or ""), "#nav-home should be active"
            assert "active" in (page.locator("#tab-home").get_attribute("class") or ""), "#tab-home should be active"
            assert "active" not in (page.locator("#tab-teachers").get_attribute("class") or ""), "#tab-teachers should not be active initially"

            # Verify live metrics populated
            t_val = page.locator("#home-stat-teachers").inner_text().strip()
            c_val = page.locator("#home-stat-courses").inner_text().strip()
            r_val = page.locator("#home-stat-rooms").inner_text().strip()
            s_val = page.locator("#home-stat-slots").inner_text().strip()
            terms = page.locator("#home-active-terms").inner_text().strip()
            print(f"Live Stats -> Teachers: {t_val} | Courses: {c_val} | Rooms: {r_val} | Slots: {s_val} | Active Terms: {terms}")
            assert t_val != "—" and int(t_val) > 0, f"Teachers stat not populated: {t_val}"
            assert c_val != "—" and int(c_val) > 0, f"Courses stat not populated: {c_val}"
            assert r_val != "—" and int(r_val) > 0, f"Rooms stat not populated: {r_val}"

            # Capture above-the-fold and full-page screenshots of Homepage
            page.screenshot(path="screenshots/home_01_above_fold.png")
            page.screenshot(path="screenshots/home_02_full_page.png", full_page=True)
            print("Saved welcome and home screenshots.")

            # Test interactive navigation from Home cards/buttons
            page.locator(".home-stat-card").nth(1).click()  # Courses card
            time.sleep(0.4)
            assert "active" in (page.locator("#tab-courses").get_attribute("class") or ""), "Clicking Courses card should open Courses tab"

            # Test clicking Brand logo returns to Home
            page.locator(".brand").click()
            time.sleep(0.4)
            assert "active" in (page.locator("#tab-home").get_attribute("class") or ""), "Clicking brand logo should return to Home"

            # Test Bulk Hub button from Hero
            page.locator(".home-hero-actions button", has_text="Bulk Import / Export").click()
            time.sleep(0.4)
            assert "open" in (page.locator("#modal-bulk-import").get_attribute("class") or ""), "Bulk Hub modal should open"
            page.locator("#modal-bulk-import .modal-close").click()
            time.sleep(0.3)

            # Test Step 1 link -> Time Slots
            page.locator(".home-step-card button", has_text="Configure Time Slots").click()
            time.sleep(0.4)
            assert "active" in (page.locator("#tab-timeslots").get_attribute("class") or ""), "Step 1 link should open Time Slots"

            if console_errors:
                print("Console errors found:", console_errors)
                raise RuntimeError(f"Console errors: {console_errors}")

            browser.close()
            print("All WelcomePage & Homepage UI checks PASSED with 0 console errors!")
    finally:
        if proc is not None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default=None, help="Optional existing base URL")
    args = parser.parse_args()
    run(args.url)

