import os

from playwright.sync_api import expect, sync_playwright

from evaluate import base

with sync_playwright() as p:
    browser = p.chromium.launch()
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
