"""Run with python tests/browser.py and Playwright plus system Chromium."""
import os
import re
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path="/usr/bin/chromium")
    for width in (375, 1440):
        page = browser.new_page(viewport={"width": width, "height": 850})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(os.getenv("APP_URL", "http://127.0.0.1:3000/"))
        assert page.input_value("#quality") == "20000"
        assert not page.locator("#optional").count()
        assert not page.locator("#extra,#policy,#spend").count()
        assert page.locator("#goal option").all_text_contents() == ["Maximize damage", "Deal at least 1 hp"]
        assert page.get_by_label("Enemy Armor", exact=True).is_visible()
        assert page.get_by_label("Reroll tokens", exact=True).is_visible()
        assert page.get_by_label("Enemy HP", exact=True).is_visible()
        assert page.locator(".pool input").count() == 3 and not page.locator("#w").count()
        assert page.inner_text("#advanced summary") == "Settings"
        assert page.inner_text("#run") == "Calculate optimal dice"
        def set_number(selector, value):
            if width > 740:
                page.fill(selector, value)
                return
            assert page.is_editable(selector)
            delta = int(value) - int(page.input_value(selector))
            buttons = page.locator(f'button[aria-controls="{selector[1:]}"]')
            for _ in range(abs(delta)):
                buttons.nth(int(delta > 0)).click(timeout=2000)
            assert page.input_value(selector) == value

        if width <= 740:
            set_number("#rr", "0")
            assert page.get_by_role("button", name="Decrease Reroll tokens").is_disabled()
            page.click("#y")
            assert page.locator("#y").evaluate("el => el === document.activeElement && el.inputMode === 'numeric'")
            page.fill("#y", "")
            page.keyboard.type("10")
            assert page.input_value("#y") == "10"
            assert page.get_by_role("button", name="Increase Yellow Might").is_disabled()
            set_number("#y", "9")
            page.fill("#def", "12")
            set_number("#def", "13")
            page.fill("#def", "1")
            assert page.get_by_role("button", name="Decrease Enemy Armor").is_disabled()
        else:
            pool = page.locator(".pool .numeric")
            boxes = [item.bounding_box() for item in pool.all()]
            assert all(abs(b["x"] - a["x"] - a["width"] - 16) < 1 for a, b in zip(boxes, boxes[1:]))
            container = page.locator(".numbers.pool").bounding_box()
            assert abs(boxes[-1]["x"] + boxes[-1]["width"] - container["x"] - container["width"]) < 1
            assert page.locator("#setup .stepper button:visible").count() == 10
            for field in ("def", "hp", "mod", "rr", "emp"):
                entry = page.locator("#" + field)
                minimum = entry.get_attribute("min")
                entry.fill(minimum)
                buttons = page.locator(f'button[aria-controls="{field}"]')
                assert buttons.first.is_disabled()
                buttons.last.click()
                assert entry.input_value() == str(int(minimum) + 1)
                buttons.first.click()
                assert entry.input_value() == minimum
            for name, field in zip(("Yellow", "Red", "Black"), ("#y", "#r", "#b")):
                page.fill(field, "9")
                plus = page.get_by_role("button", name="Increase " + name + " Might")
                plus.click()
                assert page.input_value(field) == "10" and plus.is_disabled()
                page.get_by_role("button", name="Decrease " + name + " Might").click()
                assert page.input_value(field) == "9"
                page.fill(field, "0")
            page.fill("#rr", "")
            page.press("#rr", "Tab")
            assert page.input_value("#rr") == "0"
            page.fill("#def", "")
            page.click("#run")
            assert page.input_value("#def") == "0" and not page.is_visible("#results")
        set_number("#def", "7")
        set_number("#y", "2")
        page.select_option("#mode", "check")
        assert page.input_value("#def") == "5" and page.input_value("#rr") == "1"
        set_number("#def", "4")
        set_number("#rr", "3")
        page.select_option("#mode", "round")
        assert page.input_value("#y") == "0" and page.input_value("#def") == "5"
        set_number("#y", "1")
        set_number("#def", "6")
        for mode, armor, rerolls in [("combat","7","0"),("check","4","3"),("round","6","1")]:
            page.select_option("#mode", mode)
            assert page.input_value("#def") == armor and page.input_value("#rr") == rerolls
        assert page.input_value("#y") == "1"
        page.select_option("#mode", "combat")
        assert page.input_value("#y") == "2"
        page.reload()
        page.click("#advanced summary")
        page.select_option("#quality", "5000")

        def run():
            page.click("#run")
            page.wait_for_selector("#results:visible")
            assert not errors, errors
            assert not page.is_visible("#status")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            if page.input_value("#mode") == "combat":
                assert page.is_visible("#outcomes")
                assert page.is_visible("#autoFailHeader")
                assert page.locator("#stats small").nth(1).inner_text() == "Auto-Fail Rate"
                assert abs(sum(float(x[:-1]) for x in page.locator("#hist b").all_text_contents()) - 100) < .1
            assert page.locator(".scroll").evaluate("el => el.scrollWidth <= el.clientWidth")
            assert page.locator("#rows tr").first.evaluate("el => getComputedStyle(el).display") == ("grid" if width <= 740 else "table-row")
            if page.input_value("#mode") != "combat":
                expected = ["Success Rate", "Empowered Tokens", "Avg Rerolls"]
                assert page.is_hidden("#autoFailHeader")
                assert page.inner_text("#averageHeader") == "Avg Total"
                assert not page.locator('#rows [data-label="Auto-Fail Rate"]').count()
                assert page.locator("#stats small").all_text_contents() == expected
                assert page.locator("#rows tr").first.locator("td").count() == 5
            assert page.is_visible("#roundRisk") == (page.input_value("#mode") == "round")
            return page.inner_text("#stats")

        set_number("#emp", "0")
        assert page.inner_text("#mightPool h2") == "Dice Pool"
        for color in ("Yellow", "Red", "Black"):
            assert page.get_by_role("spinbutton", name=color + " Might").is_visible()
        assert page.locator(".pool button:visible").count() == 6
        def check_attack_columns(prediction=False):
            row = page.locator("#rows .selected")
            assert row.locator("td:visible").count() == (3 + prediction if width <= 740 else 6)
            assert row.locator('[data-label="Avg Damage"]').inner_text() == page.locator("#summary strong").first.inner_text()
            if width <= 740 and prediction:
                assert row.locator(".mobileGuess").inner_text().lower() in ("hit", "miss")

        standard = run()
        check_attack_columns()
        if width <= 740:
            stats = page.locator("#stats > div")
            empower, reroll = [stats.nth(i).bounding_box() for i in (3, 4)]
            assert stats.nth(3).evaluate("el => getComputedStyle(el).borderTopWidth") == "0px"
            assert reroll["y"] > empower["y"] > stats.nth(1).bounding_box()["y"]
            assert empower["x"] == reroll["x"]
        padding = page.locator("#rows td:last-child").first.evaluate("el => getComputedStyle(el).paddingRight")
        assert padding == ("24px" if width > 740 else "0px")
        assert all(len(v.partition(".")[2]) <= 2 for v in page.locator("#rows td:last-child").all_text_contents())
        assert page.locator("#rows tr").count() == 11
        page.select_option("#goal", "hit")
        run()
        assert page.inner_text("#objective") == "Missing Minimized"
        chances = [float(x.rstrip("%")) for x in page.locator("#rows td:nth-child(2)").all_text_contents()]
        assert chances == sorted(chances, reverse=True)
        page.select_option("#goal", "avg")
        page.select_option("#ability", "bs")
        assert not page.locator("#rear, #rearLabel").count()
        run()
        check_attack_columns()
        assert "Rear · Empowered ×5" in page.inner_text("#best")
        assert not page.locator("#rows td:first-child small").count()
        assert page.locator("#rows tr").count() > 11
        page.select_option("#ability", "normal")
        assert run() == standard
        assert page.locator("#rows tr").count() == 11
        set_number("#emp", "1")
        page.select_option("#ability", "ps")
        run()
        assert page.locator("#prediction, #predictionLabel").count() == 0

        def check_predictions():
            pools = page.locator("#rows td:first-child").all_text_contents()
            hits = sorted(x.removesuffix("Predict hit") for x in pools if x.endswith("Predict hit"))
            misses = sorted(x.removesuffix("Predict miss") for x in pools if x.endswith("Predict miss"))
            assert hits == misses and len(hits) > 20

        check_predictions()
        page.locator("#rows tr").filter(has_text="Predict miss").first.click()
        assert "Predict miss" in page.inner_text("#best")
        check_attack_columns(True)
        if width <= 740:
            assert page.locator("#best .prediction small").evaluate(
                "el => getComputedStyle(el).color === getComputedStyle(document.querySelector('#rows .mobileGuess')).color")
        assert "Predict miss" in page.text_content("#rows .selected")
        rates = page.inner_text("#missRates")
        assert rates.startswith("Initial miss chance ")
        assert rates.endswith("After reroll(s) " + page.locator("#stats .big").nth(1).inner_text())
        assert float(rates.split()[3].rstrip("%")) > float(rates.split()[-1].rstrip("%"))
        page.select_option("#goal", "hit")
        set_number("#rr", "0")
        run()
        check_predictions()
        page.locator("#rows tr").filter(has_text="Predict hit").first.click()
        assert "Predict hit" in page.inner_text("#best")
        rates = page.inner_text("#missRates").split()
        assert rates[3] == rates[-1], rates
        page.select_option("#goal", "avg")
        set_number("#rr", "1")
        page.select_option("#ability", "qt")
        run()
        assert page.is_hidden("#missRates")
        assert page.locator("th").all_text_contents()[1:3] == ["Correct Answer", "Success Rate"]
        assert page.is_visible("#guessHeader")
        assert page.inner_text("#damageAxis") == "Damage drawn"
        assert page.inner_text("#target") == "Priority Target Armor"
        assert page.inner_text("#hpLabel") == "Priority Target HP"
        assert page.inner_text("#distribution") == "Damage Distribution"
        for i in (0, 1):
            row = page.locator("#rows tr").nth(i)
            row.click()
            assert row.locator("td:visible").count() == (4 if width <= 740 else 7)
            guess = row.locator("small").inner_text()
            rate = row.locator(".guessRate").inner_text()
            assert page.inner_text("#summary") == "Expected Damage: " + page.locator("#stats .big").nth(2).inner_text()
            assert float(row.locator('[data-label="Avg Damage"]').inner_text()) <= int(page.input_value("#hp"))
            gold = page.locator("#hist .accepted b").all_text_contents()
            assert abs(sum(float(v[:-1]) for v in gold) - float(rate[:-1])) < 0.04
            assert re.fullmatch(r"Predict \d+ drawn dmg", guess)
            assert re.fullmatch(r"\d+\.\d{2}%", rate)
            assert guess[:-3] + "damage · Correct guess " + rate in page.inner_text("#best")
        assert not page.locator("#quill, #quillLabel").count()
        assert "Animus" not in page.inner_text("#rows")
        page.select_option("#mode", "check")
        assert page.inner_text("#target") == "Check difficulty"
        assert page.input_value("#checkEmp") == "0"
        page.locator('button[aria-controls="checkEmp"]').last.click()
        assert page.input_value("#checkEmp") == "1"
        page.locator('button[aria-controls="checkEmp"]').first.click()
        assert not page.is_visible("#mightPool")
        assert not page.locator("#hp:visible,#goal:visible,#ability:visible").count()
        assert page.is_disabled("#ability")
        run()
        assert not page.is_visible("#objective")
        assert not page.is_visible("#outcomes")
        assert page.is_hidden("#guessHeader")

        assert page.locator("#rows tr:first-child td:visible").count() == (2 if width <= 740 else 5)
        def check_mobile_dice_layout():
            if width > 740:
                return
            for dice, stats in [("#best", "#stats > div:first-child"),
                                ("#rows tr:first-child td:first-child", "#rows tr:first-child td[data-label]:visible")]:
                box = page.locator(dice).bounding_box()
                cells = [cell.bounding_box() for cell in page.locator(stats).all()]
                assert all(box["x"] + box["width"] <= cell["x"] for cell in cells)
                center = box["y"] + box["height"] / 2
                assert min(c["y"] for c in cells) <= center <= max(c["y"] + c["height"] for c in cells)

        check_mobile_dice_layout()
        set_number("#checkEmp","1")
        run()
        assert page.locator("#rows .d3").count()
        check_mobile_dice_layout()
        set_number("#checkEmp","0")
        page.select_option("#mode","round")
        assert page.inner_text("#target") == "Enemy Armor"
        assert not page.locator("#hp:visible,#ability:visible,#goal:visible").count()
        set_number("#emp","0")
        set_number("#y","1")
        run()
        assert not page.is_visible("#outcomes")
        assert "Chance of losing HP" in page.inner_text("#roundRisk")
        if width <= 740:
            assert page.locator("#advanced #roundHint").is_visible()
            header = page.locator("#mightPool h2").bounding_box()
            settings = page.locator("#advanced summary").bounding_box()
            assert abs(header["y"] - settings["y"]) < 10
        assert page.locator("#rows tr:first-child td:visible").count() == (2 if width <= 740 else 5)
        for i in (0, 1):
            page.locator("#rows tr").nth(i).click()
            success = float(page.locator("#stats .big").first.inner_text().rstrip("%"))
            risk = float(page.inner_text("#riskValue").rstrip("%"))
            assert abs(success + risk - 100) < .02
        assert page.locator("#rows tr").count() == 21
        page.select_option("#mode","check")
        run()
        assert not page.locator("#rows .d1").count()
        page.select_option("#mode", "combat")
        set_number("#y","0")
        page.select_option("#ability", "normal")
        set_number("#emp", "0")
        assert run() == standard
        page.select_option("#mode", "check")
        run()
        assert page.locator("#rows tr").count() == 10
        page.select_option("#mode", "combat")
        set_number("#y", "1")
        set_number("#def", "2")
        set_number("#hp", "6")
        set_number("#rr", "0")
        run()
        assert page.locator("#stats .big").nth(2).inner_text() == "4.00"
        assert page.locator("#rows tr").first.locator("td").nth(3).inner_text() == "1.84"
        assert page.locator("#rows tr").first.locator(".dice").all_text_contents() == ["3W","1Y"]
        assert page.locator("#stats .big").all_text_contents()[-2:] == ["0", "0"]
        assert page.inner_text("#poolTitle") == "Optimal Strategy"
        assert page.inner_text("#distribution") == "Damage Distribution"
        assert page.inner_text("#damageAxis") == "Damage dealt"
        labels = ["Success Rate", "Auto-Fail Rate", "Avg Damage", "Empowered Tokens", "Avg Rerolls"]
        assert page.locator("#stats small").all_text_contents() == [*labels[:2], "Average Total", *labels[3:]]
        assert page.inner_text("#objective") == "Highest Avg"
        assert "Chance of 0 damage" in page.inner_text("#summary")
        assert page.locator("#results").get_by_text("Top Configurations", exact=True).is_visible()
        assert page.locator("th:not([hidden])").all_text_contents() == ["Dice Combination", *labels]
        assert page.locator("#summary strong").all_text_contents() == ["1.84", "2", "40.74%"]
        page.locator("#rows tr").nth(1).click()
        selected = page.locator("#stats .big").all_text_contents()
        selected[2] = page.locator("#summary strong").first.inner_text()
        assert selected == page.locator("#rows .selected td[data-label]").all_text_contents()
        assert page.locator("#summary strong").last.inner_text() == page.locator("#hist b").first.inner_text()
        if width <= 740:
            label = page.locator("#hist span").first.bounding_box()
            bar = page.locator("#hist .bar").first.bounding_box()
            assert bar["x"] - label["x"] < 20
        set_number("#hp", "1")
        run()
        assert page.locator("#hist span").all_text_contents() == ["0","1"]
        set_number("#hp", "6")
        page.select_option("#ability", "bs")
        assert page.inner_text("#ability option:checked") == "Avi · Backstab (Rear)"
        for color in ("y", "r", "b"):
            set_number("#" + color, "2")
        for goal, badge in (("avg", "Highest Avg"), ("hit", "Missing Minimized")):
            page.select_option("#goal", goal)
            run()
            sizes = page.locator("#results .dice").evaluate_all(
                "els => new Set(els.map(e => e.offsetWidth + 'x' + e.offsetHeight)).size")
            assert sizes == 1
            if width <= 740:
                four = page.locator("#rows td:has(.dicePair)").first
                for viewport, wraps in [(320, True), (390, False)]:
                    page.set_viewport_size({"width": viewport, "height": 850})
                    a, b, c, d = [die.bounding_box() for die in four.locator(".dice").all()]
                    assert a["y"] == b["y"] and c["y"] == d["y"]
                    assert (a["y"] < c["y"]) == wraps
                page.set_viewport_size({"width": width, "height": 850})
            assert page.locator("#best .dice").all_text_contents() == (["3B"] if goal == "avg" else ["2B"])
            page.locator("#rows tr").nth(1).click()
            assert page.is_visible("#objective") and page.inner_text("#objective") == badge
            assert page.locator("#stats small").nth(1).inner_text() == "Auto-Fail Rate"
        page.select_option("#ability", "normal")
        assert page.input_value("#mod") == "0"
        assert page.locator("#setup .numbers input:visible").evaluate_all(
            "fields => fields.map(f => f.id)") == ["def", "hp", "mod", "rr", "emp"]
        for color in ("y", "r", "b"):
            set_number("#" + color, "0")
        set_number("#mod", "2")
        run()
        assert page.locator("#stats .big").first.inner_text() == "100.00%"
        page.select_option("#ability", "huntress")
        assert page.is_hidden("#mod") and page.is_visible("#falcons")
        if width <= 740:
            assert page.locator("#mode").bounding_box()["y"] == page.locator("#goal").bounding_box()["y"]
            assert page.locator("#ability").bounding_box()["width"] > 2 * page.locator("#mode").bounding_box()["width"]
            assert len({page.locator("#" + name).bounding_box()["y"] for name in ("def", "hp", "falcons")}) == 1
        assert not page.is_checked("#rearLeap")
        page.fill("#falcons", "3")
        assert page.input_value("#falcons") == "2"
        assert page.locator('button[aria-controls="falcons"]').last.is_disabled()
        page.fill("#falcons", "0")
        run()
        assert "Total Empowered from Falcons ×0" in page.inner_text("#best")
        set_number("#falcons", "2")
        run()
        check_attack_columns()
        assert "Total Empowered from Falcons ×2" in page.inner_text("#best")
        assert not page.locator("#rows td:first-child small").count()
        assert page.locator("#rows .d2").count() and not page.locator("#rows .d3").count()
        assert page.locator("#stats .big").first.inner_text() != "100.00%"
        page.check("#rearLeap")
        run()
        assert "Total Empowered from Falcons ×4" in page.inner_text("#best")
        assert not page.locator("#rows td:first-child small").count()
        assert page.locator("#rows .d3").count()
        set_number("#emp", "1")
        set_number("#rr", "1")
        run()
        assert "2B" in page.inner_text("#rows")
        page.locator("#rows tr").filter(has_text="2B").first.click()
        assert "Total Empowered from Falcons ×4" in page.inner_text("#best")
        assert page.locator("#stats .big").nth(3).inner_text() == "1"
        for mode in ("check", "round"):
            page.select_option("#mode", mode)
            assert not page.locator("#rearLeap:visible,#falcons:visible,#mod:visible").count()
        page.select_option("#mode", "combat")
        page.select_option("#ability", "normal")
        assert page.input_value("#mod") == "2" and page.is_hidden("#rearLeap")
        assert not page.locator('#mode option[value="heal"]').count()
        page.select_option("#ability", "heal")
        assert page.input_value("#mode") == "combat" and page.is_visible("#ability")
        assert not page.locator("#goal:visible,#hp:visible,#def:visible,#mod:visible").count()
        assert not page.locator("#mightPool:visible,#advanced:visible,#rr:visible,#emp:visible,#checkEmp:visible").count()
        page.fill("#allyCurrent", "0")
        page.fill("#allyMax", "1")
        assert page.inner_text("#healDifficulty") == "2"
        for tokens, chance in [("0", "55.56%"), ("2", "70.37%")]:
            page.fill("#healToken", tokens)
            assert page.input_value("#healToken") == str(min(1, int(tokens)))
            page.click("#run")
            assert page.locator("#healRows button").count() == 10
            page.locator("#healRows").get_by_text("1W", exact=True).click()
            assert page.locator("#healStats .big").nth(1).inner_text() == chance
        page.fill("#allyCurrent", "1")
        page.click("#run")
        assert "full HP" in page.inner_text("#status") and page.is_hidden("#healing")
        for mode in ("check", "round"):
            page.select_option("#mode", mode)
            assert page.is_hidden("#healHint") and page.is_visible("#rr")
            page.click("#run")
            page.wait_for_selector("#results")
            assert page.is_hidden("#healing")
        page.select_option("#mode", "combat")
        assert page.is_visible("#healHint") and page.input_value("#allyCurrent") == "1"
        page.select_option("#ability", "normal")
        assert page.is_visible("#goal") and page.is_visible("#hp")
        assert page.is_visible("#rr") and page.is_hidden("#healHint")
        assert not errors, errors
        print(width, "passed")
        page.close()
    browser.close()
