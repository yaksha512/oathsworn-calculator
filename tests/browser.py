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
        assert page.locator("#goal option").all_text_contents() == ["Maximize damage", "Deal at least 1 hp"]
        assert page.get_by_label("Enemy Defense").is_visible()
        assert page.get_by_label("Enemy Remaining HP").is_visible()
        assert page.locator(".pool input").count() == 3 and not page.locator("#w").count()
        page.click("#advanced summary")
        page.select_option("#quality", "5000")

        def run():
            page.click("#run")
            page.wait_for_selector("#results:visible")
            assert not errors, errors
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            assert abs(sum(float(x[:-1]) for x in page.locator("#hist b").all_text_contents()) - 100) < .1
            return page.inner_text("#stats")

        assert not page.is_visible("#predictionLabel")
        page.fill("#emp", "0")
        standard = run()
        assert page.locator("#rows tr").count() == 11
        page.select_option("#goal", "hit")
        run()
        chances = [float(x.rstrip("%")) for x in page.locator("#rows td:nth-child(3)").all_text_contents()]
        assert chances == sorted(chances, reverse=True)
        page.select_option("#goal", "avg")
        page.select_option("#ability", "bs")
        assert page.locator("#rows tr").count()
        run()
        before = page.locator("#rows tr").count()
        page.select_option("#rear", "yes")
        assert "Battleflow" in run()
        assert page.locator("#rows tr").count() > before
        page.fill("#emp", "1")
        page.select_option("#ability", "ps")
        assert "Correct initial" in run()
        rows = page.inner_text("#rows")
        assert rows.count("Predict hit") == rows.count("Predict miss") == 20
        page.locator("#rows tr").filter(has_text="Predict miss").first.click()
        assert "Predict miss" in page.inner_text("#best")
        assert "predict hit instead" in page.inner_text("#comparison")
        page.select_option("#prediction", "hit")
        run()
        assert "Predict miss" not in page.inner_text("#rows")
        page.select_option("#ability", "qt")
        assert "Animus" in run()
        page.select_option("#mode", "check")
        assert page.inner_text("#target") == "Check difficulty"
        assert page.input_value("#checkEmp") == "0"
        assert not page.is_visible("#mightPool") and not page.is_visible("#optional")
        assert not page.locator("#hp:visible,#goal:visible,#ability:visible").count()
        assert page.is_disabled("#ability") and not page.is_visible("#quillLabel")
        assert "Check success" in run() and "Animus" not in page.inner_text("#stats")
        page.fill("#checkEmp","1")
        run()
        assert page.locator("#rows .d3").count()
        page.fill("#checkEmp","0")
        page.select_option("#mode","round")
        assert page.inner_text("#target") == "Enemy Defense"
        assert not page.locator("#hp:visible,#ability:visible,#goal:visible,#optional:visible").count()
        page.fill("#emp","0")
        page.fill("#y","1")
        assert "Lose 1 HP" in run()
        assert page.locator("#rows tr").count() == 21
        page.select_option("#mode","check")
        run()
        assert not page.locator("#rows .d1").count()
        page.select_option("#mode", "combat")
        page.fill("#y","0")
        page.select_option("#ability", "normal")
        page.fill("#emp", "0")
        assert run() == standard
        page.select_option("#mode", "check")
        run()
        assert page.locator("#rows tr").count() == 10
        page.select_option("#mode", "combat")
        page.fill("#y", "1")
        page.fill("#def", "2")
        page.fill("#hp", "6")
        page.fill("#rr", "0")
        assert "1.836" in run()
        assert page.locator("#rows tr").first.locator(".dice").all_text_contents() == ["3W","1Y"]
        assert "directly" in page.inner_text("#status") and page.is_visible("#reason")
        page.fill("#hp", "1")
        run()
        assert page.locator("#hist span").all_text_contents() == ["0 HP","1 HP"]
        print(width, "passed")
        page.close()
    browser.close()
