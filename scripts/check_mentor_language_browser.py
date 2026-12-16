"""Playwright regression for the mentor language dropdown on a running demo app."""

import argparse
import re
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://localhost:8501")
    parser.add_argument("--browser", type=Path, required=True, help="Path to Chrome or Edge")
    args = parser.parse_args()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.browser)
        try:
            page = browser.new_page(viewport={"width": 1440, "height": 940})
            page.goto(args.url)
            page.get_by_role("combobox", name="Demóprofil").click()
            page.get_by_role("option", name=re.compile(r"\(P001\)$")).click()
            page.get_by_role("button", name="Belépés").click()
            page.get_by_test_id("stSidebar").get_by_role("link", name="Mentorkeresés").click()
            topic = page.get_by_role("combobox", name="Mentorálási témák")
            topic.fill("Power BI")
            page.get_by_role("option", name="Power BI", exact=True).click()
            page.keyboard.press("Escape")
            expect(page.get_by_role("button", name="Remove Power BI")).to_be_visible()

            languages = page.get_by_role("combobox", name="Mentorálás nyelvei")
            languages.evaluate("(input) => input.scrollIntoView({block: 'center'})")
            languages.click()
            page.get_by_role("option", name="magyar", exact=True).click()
            selected = page.get_by_role("button", name="Remove magyar")
            page.keyboard.press("Escape")
            expect(selected).to_be_visible()
            selected.click()
            languages.fill("magyar")
            languages.press("ArrowDown")
            languages.press("Enter")
            page.keyboard.press("Escape")
            expect(selected).to_be_visible()
        finally:
            browser.close()


if __name__ == "__main__":
    main()
