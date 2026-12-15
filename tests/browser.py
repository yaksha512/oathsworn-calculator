"""Run with python tests/browser.py and Playwright plus system Chromium."""
import os
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path="/usr/bin/chromium")
    for width in (375, 1440):
        page = browser.new_page(viewport={"width": width, "height": 850})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(os.getenv("APP_URL", "http://127.0.0.1:3000/"))
        assert page.input_value("#quality") == "20000" and page.input_value("#optional") == "no"
        assert not page.locator("#extra,#mod,#policy,#spend").count()
        page.click("#advanced summary")
        page.select_option("#quality", "5000")
        page.fill("#w", "3")

        def run():
            page.click("#run")
            page.wait_for_selector("#results:visible")
            assert not errors, errors
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            assert abs(sum(float(x[:-1]) for x in page.locator("#hist b").all_text_contents()) - 100) < .1
            return page.inner_text("#stats")

        assert not page.is_visible("#predictionLabel")
        standard = run()
        page.select_option("#ability", "bs")
        assert page.locator("#rows tr").count()
        run()
        before = page.locator("#rows tr").count()
        page.select_option("#rear", "yes")
        assert "Battleflow" in run()
        assert page.locator("#rows tr").count() > before
        page.select_option("#ability", "ps")
        page.fill("#w", "10")
        assert "Correct initial" in run()
        rows = page.inner_text("#rows")
        assert rows.count("Predict hit") == rows.count("Predict miss") == 20
        page.locator("#rows tr").filter(has_text="Predict miss").first.click()
        assert "Predict miss" in page.inner_text("#best")
        assert "predict hit instead" in page.inner_text("#comparison")
        page.fill("#w", "1")
        page.select_option("#prediction", "hit")
        run()
        assert "Predict miss" not in page.inner_text("#rows")
        page.select_option("#ability", "qt")
        assert "Animus" in run()
        page.select_option("#mode", "check")
        assert page.inner_text("#target") == "Target sum"
        assert not page.locator("#hp:visible,#goal:visible,#ability:visible").count()
        assert page.is_disabled("#ability") and not page.is_visible("#quillLabel")
        assert "Check success" in run() and "Animus" not in page.inner_text("#stats")
        page.select_option("#mode", "combat")
        page.select_option("#ability", "normal")
        page.fill("#w", "3")
        assert run() == standard
        page.fill("#w", "0")
        page.select_option("#mode", "check")
        page.click("#run")
        assert "at least one die" in page.inner_text("#status") and not page.is_visible("#results")
        print(width, "passed")
        page.close()
    browser.close()
