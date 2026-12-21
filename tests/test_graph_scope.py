"""Optional browser regression. Uses only the built-in demo and fictional records."""
from pathlib import Path
import unittest

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


@unittest.skipUnless(sync_playwright, "Optional Playwright browser check")
class ProjectJump(unittest.TestCase):
    def test_reset_to_overview(self):
        with sync_playwright() as pw:
            import shutil
            import os
            chrome = shutil.which("google-chrome") or shutil.which("chrome")
            if not chrome and not (Path(os.getenv("PROGRAMFILES", "")) / "Google/Chrome/Application/chrome.exe").is_file():
                if not Path(pw.chromium.executable_path).is_file():
                    self.skipTest("Chrome or Playwright Chromium is required")
                browser = pw.chromium.launch(headless=True)
            else:
                browser = pw.chromium.launch(channel="chrome", headless=True)
            try:
                page = browser.new_page(viewport={"width": 1360, "height": 820})
                page.set_default_timeout(4000)
                page.goto((Path(__file__).resolve().parents[1] / "Explorer.html").as_uri() + "#demo")
                page.locator("#viewGraph").click()
                menu = page.locator("[data-control=legend]")
                menu.click()
                page.get_by_role("option", name="Print Studio", exact=True).click()
                self.assertEqual(page.locator("#name").inner_text(), "Print Studio")
                page.locator("#local").click()
                menu.click()
                page.get_by_role("option", name="All projects", exact=True).click()
                self.assertEqual(menu.inner_text(), "All projects")
                self.assertEqual(page.locator("#name").inner_text(), "Brain")
                self.assertEqual(page.locator("#global").get_attribute("aria-pressed"), "true")
                page.locator("#fit").click()
                self.assertEqual(menu.inner_text(), "All projects")
                page.locator("#back").click()
                self.assertEqual(menu.inner_text(), "Print Studio")
                menu.press("Home")
                menu.press("Enter")
                self.assertEqual(menu.inner_text(), "All projects")
                page.locator("#local").click()
                menu.press("Home")
                menu.press("Enter")
                self.assertEqual(page.locator("#global").get_attribute("aria-pressed"), "true")
                page.evaluate("read([['Projects/Atlas/Test.md','# Test'],['Projects/Harbor/Book.md','# Book']], 'Example', false)")
                menu.click()
                page.get_by_role("option", name="Harbor", exact=True).click()
                menu.click()
                page.get_by_role("option", name="All projects", exact=True).click()
                page.locator("#fit").click()
                self.assertEqual(menu.inner_text(), "All projects")
            finally:
                browser.close()
