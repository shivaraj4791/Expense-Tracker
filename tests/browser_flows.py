"""Browser regression test. Starts its own Streamlit process and a disposable SQLite DB."""
import csv
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
from datetime import date, timedelta
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def exercise(page):
    find = page.locator

    def action(name):
        find(f'button[data-action="{name}"]:visible').first.click()

    def visit(name):
        find(f'nav [data-id="{name}"]').click()

    def save():
        find('dialog form:visible .buttons button:last-child').click()
        expect(find("dialog")).to_be_hidden(timeout=12000)

    def value(name, text):
        find(f'[name="{name}"]:visible').fill(text)

    def check_sizes():
        for width in [320, 375, 768, 1024, 1440]:
            page.set_viewport_size({"width": width, "height": 920})
            assert find("#tracker").evaluate("el=>el.scrollWidth<=el.clientWidth"), width
            assert not find("button:visible").evaluate_all(
                "bs=>bs.some(b=>!b.innerText.trim() && !b.ariaLabel)"
            )

    def exported():
        with page.expect_download() as result:
            action("export")
        with result.value.path().open(encoding="utf-8-sig", newline="") as file:
            return list(csv.DictReader(file))

    def upload(content):
        find('[type=file]').set_input_files({
            "name": "sample.csv", "mimeType": "text/csv", "buffer": content.encode()
        })

    expect(find(".blank")).to_be_visible(timeout=15000)
    visit("Insights")
    expect(find("#convert")).to_be_visible(timeout=18000)
    expect(find(".insight-grid")).to_contain_text("three past months")
    visit("Overview")
    action("add")
    value("amount", "0")
    find("dialog .primary").click()
    expect(find("dialog")).to_be_visible()
    value("amount", "3.45")
    value("description", "A [test] <b>")
    action("suggest")
    expect(find("dialog [role=alert]")).to_contain_text("15")
    save()
    expect(find(".total")).to_contain_text("3.45")
    page.reload()
    expect(find(".description").first).to_have_text("A [test] <b>")
    expect(find(".description b")).to_have_count(0)
    action("edit")
    value("description", "Draft")
    action("confirm")
    find('form[data-action=delete] [data-action=cancel]').click()
    expect(find('[name=description]')).to_have_value("Draft")
    action("confirm")
    page.keyboard.press("Escape")
    expect(find('[name=description]')).to_have_value("Draft")
    save()
    expect(find(".description")).to_have_text("Draft")
    action("edit")
    action("confirm")
    save()
    expect(find(".blank")).to_be_visible()
    print("PASS empty, validation, add, persistence, edit, cancel and delete")

    today = date.today()
    first = today.replace(day=1)
    history = [first]
    for _ in range(3):
        history.append((history[-1]-timedelta(days=1)).replace(day=1))
    header = "date,amount,category,description,payment_method\n"
    rows = [f"{today},{i+1},Food,Tea [{i}],Cash\n" for i in range(15)]
    rows.extend(f"{today},2,Group {i},Book,UPI\n" for i in range(7))
    rows.extend(f"{d},30,Transport,Bus,UPI\n" for d in history[1:])
    action("import")
    find('[type=file]').set_input_files({
        "name": "wrong.txt", "mimeType": "text/plain", "buffer": header.encode()
    })
    find("dialog .primary").click()
    expect(find("dialog [role=alert]")).to_contain_text(".csv")
    upload("x" * (1024 * 1024 + 1))
    find("dialog .primary").click()
    expect(find("dialog [role=alert]")).to_contain_text("1 MiB")
    upload(header + rows[0] + "bad,3,Food,X,Cash")
    find('dialog .primary').click()
    expect(find("dialog [role=alert]")).to_contain_text("Row 3")
    upload(header + "".join(rows))
    save()
    expect(find("#results h2")).to_have_text("25 transactions")
    check_sizes()
    action("next")
    expect(find(".pagination")).to_contain_text("2 of 3")
    action("prev")
    find("#query").fill("[14]")
    visit("Budgets")
    visit("Transactions")
    expect(find("#query")).to_have_value("[14]")
    expect(find("#results h2")).to_have_text("1 transaction")
    assert exported()[0]["description"] == "Tea [14]"
    find("#query").fill("[missing")
    expect(find("#results")).to_contain_text("No transactions")
    action("reset")
    find("#from").fill(str(today))
    find("#to").fill(str(history[1]))
    expect(find("#results [role=alert]")).to_be_visible()
    action("reset")
    find("#order").select_option("Highest amount")
    expect(find("td.right").first).to_contain_text("30.00")
    find("summary").click()
    find('[name=filterCategory][value=Food]').check()
    page.keyboard.press("Escape")
    expect(find("details")).not_to_have_attribute("open", "")
    assert len(exported()) == 15
    print("PASS CSV validation, import, filters, sort, pagination, CSV export")

    visit("Overview")
    expect(find(".total")).to_contain_text("134.00")
    expect(find(".column[aria-disabled=true]").first).to_have_attribute("aria-label", re.compile("No entries"))
    check_sizes()
    assert len(exported()) == 22
    action("expand")
    expect(find(".category")).to_have_count(8)
    action("category")
    expect(find("#results h2")).to_have_text("15 transactions")
    expect(find("summary")).to_contain_text("Food")
    visit("Overview")
    find("#range").select_option("12 months")
    expect(find(".column")).to_have_count(12)
    find("#range").select_option("Daily")
    find(".column.selected").click()
    expect(find("#results h2")).to_have_text("22 transactions")
    visit("Overview")
    find('[data-action=month]:enabled').first.click()
    expect(find(".total")).to_contain_text("30.00")
    find("#month").select_option(str(today)[:7])
    action("all")
    expect(find("#results h2")).to_have_text("22 transactions")
    action("add")
    value("description", "Tea")
    action("suggest")
    expect(find('dialog output')).to_contain_text("Food", timeout=10000)
    action("cancel")
    visit("Budgets")
    check_sizes()
    action("budget")
    value("limit", "100")
    save()
    expect(find(".negative")).to_contain_text("20.00 over")
    visit("Overview")
    expect(find(".budgets")).to_contain_text("20.00 over")
    action("budget")
    value("limit", "0")
    save()
    expect(find(".budgets")).to_have_count(0)
    print("PASS summary, history, drilldowns, category suggestion and budget lifecycle")

    action("theme")
    page.reload()
    expect(find("#tracker")).to_have_class("dark")
    visit("Insights")
    expect(find(".prediction")).to_be_visible(timeout=12000)
    check_sizes()
    expect(find(".heat")).to_be_visible()
    expect(find(".section").first).not_to_contain_text("at least 20")
    value("amount", "42")
    value("target", "INR")
    find("#convert button").click()
    expect(find("#convert output")).to_contain_text("42.00 INR")
    find("#month").select_option(str(history[1])[:7])
    expect(find("#convert output")).to_contain_text("42.00 INR")
    expect(find(".heat")).to_contain_text("Transport")
    value("target", "USD")
    find("#convert button").click()
    expect(find("#convert [role=alert]")).to_contain_text("Rates unavailable", timeout=12000)
    assert len(exported()) == 25
    print("PASS theme, insights, conversion and offline error, responsive widths")


def main():
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as playwright:
        with socket.socket() as port_picker:
            port_picker.bind(("127.0.0.1", 0))
            port = port_picker.getsockname()[1]
        env = dict(os.environ, DATABASE_URL="sqlite:///"+Path(tmp, "test.db").as_posix(),
                   EXCHANGE_API_URL="http://127.0.0.1:1", DEFAULT_CURRENCY="INR", CURRENCY_SYMBOL="INR ")
        command = [os.environ.get("APP_PYTHON",sys.executable), "-m", "streamlit", "run", "app.py",
                   "--server.headless=true", f"--server.port={port}",
                   "--server.fileWatcherType=none"]
        server = subprocess.Popen(command, env=env, cwd=ROOT)
        try:
            browser = playwright.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
            page = browser.new_page()
            errors = []
            page.on("pageerror", lambda exc: errors.append(str(exc)))
            page.on("console", lambda msg: errors.append(msg.text) if msg.type=="error" else None)
            for _ in range(100):
                if server.poll() is not None:
                    raise RuntimeError("Streamlit stopped before the test")
                try:
                    with socket.create_connection(("127.0.0.1", port), timeout=.1):
                        break
                except OSError:
                    time.sleep(.1)
            page.goto(f"http://127.0.0.1:{port}")
            page.set_default_timeout(10000)
            exercise(page)
            assert not errors, errors
            browser.close()
        finally:
            server.terminate()
            server.wait(timeout=10)


if __name__ == "__main__":
    main()
