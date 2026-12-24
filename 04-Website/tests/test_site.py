"""Browser test (needs Playwright with Chromium). Also saves the screenshots."""
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
URL = (ROOT / "index.html").as_uri()
failures = []


def check(name, ok):
    print(("PASS  " if ok else "FAIL  ") + name)
    if not ok:
        failures.append(name)


with sync_playwright() as p:
    browser = p.chromium.launch()
    for label, size in {"desktop": (1280, 800), "mobile": (390, 844), "narrow": (320, 640)}.items():
        page = browser.new_page(viewport={"width": size[0], "height": size[1]})
        errors, requests = [], []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("request", lambda r: requests.append(r.url))
        page.goto(URL)
        check(f"{label}: no sideways scrolling",
              page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"))
        if label != "narrow":
            (ROOT / "screenshots").mkdir(exist_ok=True)
            page.screenshot(path=str(ROOT / f"screenshots/{label}.png"), full_page=True)
        button, link = page.locator(".menu-button"), page.locator("nav a").first
        if label == "desktop":
            check("desktop: links shown, menu button hidden", link.is_visible() and not button.is_visible())
        else:
            check(f"{label}: menu starts closed", button.is_visible() and not link.is_visible())
            button.click()
            check(f"{label}: menu opens", link.is_visible() and button.get_attribute("aria-expanded") == "true")
            page.keyboard.press("Escape")
            check(f"{label}: Escape closes menu", not link.is_visible())
        loaded = len(requests)
        page.click("button[type=submit]")
        check(f"{label}: empty form shows 3 errors",
              sum(bool(t) for t in page.locator(".error").all_inner_texts()) == 3)
        page.fill("#name", "Sample Person")
        page.fill("#email", "not-an-email")
        page.fill("#message", "A small made-up patio.")
        page.click("button[type=submit]")
        check(f"{label}: bad email rejected", "email" in page.inner_text("#email-error"))
        page.fill("#email", "sample@example.com")
        page.click("button[type=submit]")
        check(f"{label}: success message", "Nothing was sent or saved" in page.inner_text("#form-status"))
        check(f"{label}: form cleared", page.input_value("#name") == "")
        check(f"{label}: no network requests from the form", len(requests) == loaded and page.url == URL)
        check(f"{label}: nothing kept in the browser", page.evaluate("localStorage.length + sessionStorage.length") == 0)
        check(f"{label}: only local files loaded", all(u.startswith("file:") for u in requests))
        check(f"{label}: no console errors {errors}", not errors)
        page.close()
    browser.close()

print(f"\n{len(failures)} failure(s)")
raise SystemExit(1 if failures else 0)
