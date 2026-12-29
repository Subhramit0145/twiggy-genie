import os
from urllib.parse import urlparse

from playwright.sync_api import expect, sync_playwright

from evaluate import base


def check_recovery(browser):
    """Exercise failure paths only on the isolated local verifier."""
    context = browser.new_context()
    tab = context.new_page()
    counts = {"health": 0, "profile": 0, "chat": 0, "guest": 0}

    def intermittent(route):
        path = urlparse(route.request.url).path
        kind = {
            "/healthz": "health",
            "/api/profile": "profile",
            "/api/chat": "chat",
            "/api/eval/token": "guest",
        }[path]
        counts[kind] += 1
        if kind == "chat" or (kind in ("health", "profile") and counts[kind] == 1):
            route.fulfill(
                status=502, content_type="text/html", body="<h1>Bad gateway</h1>"
            )
        else:
            route.continue_()

    for path in ("/healthz", "/api/profile", "/api/chat", "/api/eval/token"):
        context.route(base + path, intermittent)
    tab.goto(base)
    expect(tab.locator("#connection")).to_contain_text("Reconnecting")
    expect(tab.locator(".empty")).to_be_visible(timeout=12000)
    tab.wait_for_function("navigator.serviceWorker.controller !== null", timeout=10000)
    context.set_offline(True)
    try:
        tab.reload(wait_until="domcontentloaded")
        expect(tab.locator("#connection")).to_contain_text("Reconnecting", timeout=8000)
    finally:
        context.set_offline(False)
    expect(tab.locator(".empty")).to_be_visible(timeout=15000)
    tab.locator(".pick").first.click()
    expect(tab.locator("#thread")).to_contain_text("didn’t confirm")
    assert counts["guest"] == 1 and counts["chat"] == 1, counts
    context.close()
    print("PASS: 502 recovery, cached shell, preserved session and no checkout retries")


with sync_playwright() as p:
    browser = p.chromium.launch()
    if urlparse(base).hostname in {"127.0.0.1", "localhost"}:
        check_recovery(browser)
    page = browser.new_page(viewport={"width": 1360, "height": 850})
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.goto(base)
    page.wait_for_selector(".empty")
    page.screenshot(path="desktop.png")
    page.locator("#compare").click()
    expect(page.locator(".meal")).to_have_count(3)
    expect(page.locator("#send")).to_be_enabled()
    page.screenshot(path="comparison.png")
    page.locator(".meal").first.click()
    expect(page.locator(".proof")).to_be_visible()
    page.get_by_text("Clear cart", exact=True).click()
    expect(page.locator("#count")).to_have_text("0")
    page.reload()
    page.wait_for_selector(".empty")
    page.set_viewport_size({"width": 390, "height": 844})
    page.screenshot(path="mobile.png")
    assert page.evaluate("document.body.scrollWidth <= window.innerWidth")
    page.locator(".pick").first.click()
    page.get_by_text("Yes, place order").click()
    page.get_by_text("Track order").click()
    expect(page.locator("#history article")).to_have_count(1)
    page.locator("[data-tab=chat]").click()
    if os.getenv("STEP_SECONDS") == "3":
        expect(page.locator("#thread")).to_contain_text("ACCEPTED", timeout=10000)
    page.locator("#mobile").click()
    page.locator("#share").click()
    link = page.locator("dialog input").input_value()
    page.locator("#close").click()
    guest = browser.new_page()
    guest.on("pageerror", lambda err: errors.append(str(err)))
    guest.goto(link)
    guest.locator("summary").first.click()
    guest.get_by_text("+ Add").first.click()
    expect(page.locator("#count")).to_have_text("1", timeout=8000)
    page.locator("#mobile").click()
    page.locator("#profile").click()
    page.get_by_text("Create an account").click()
    page.locator("[name=email]").fill("demo" + link[-10:].lower() + "@example.org")
    page.locator("[name=password]").fill("Test-only-" + link[-10:])
    page.get_by_text("Sign up", exact=True).click()
    expect(page.locator("#avatar")).to_have_text("D")
    assert not errors, errors
    print("PASS: responsive checkout, history, shared guest addition, account creation")
    browser.close()
