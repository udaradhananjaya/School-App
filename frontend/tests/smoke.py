"""Exercise the local demo in a real browser without using the developer's database."""

import os
import sys
from pathlib import Path
from secrets import token_urlsafe
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch
from wsgiref.simple_server import WSGIRequestHandler, make_server

import django
from django.conf import settings
from django.contrib.staticfiles.handlers import StaticFilesHandler
from django.core.management import call_command
from django.core.wsgi import get_wsgi_application
from django.db import connections
from openpyxl import load_workbook
from playwright.sync_api import expect, sync_playwright


class QuietHandler(WSGIRequestHandler):
    def log_message(self, *_args):
        pass


def exercise(origin, password, directory):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            channel=os.environ.get("SCHOOL_TEST_BROWSER", "msedge")
        )
        page = browser.new_page(viewport={"width": 1200, "height": 900})
        page.set_default_timeout(8000)
        page.goto(origin)
        page.get_by_label("Login ID").fill("demo-teacher")
        page.get_by_label("Password").fill(password)
        page.get_by_role("button", name="Sign in").click()
        page.get_by_role("link", name="Mathematics").click()
        page.get_by_role("link", name="Demo: Individual exercise").click()
        scores = page.locator("[data-score]")
        expect(scores).to_have_count(40)
        scores.nth(0).fill("0")
        scores.nth(0).press("Enter")
        expect(scores.nth(1)).to_be_focused()
        scores.nth(1).fill("8.5")
        expect(page.get_by_text("Unsaved changes")).to_be_visible()
        page.get_by_role("button", name="Save draft").click()
        expect(page.get_by_text("Draft saved.")).to_be_visible()
        expect(page.get_by_text("2 of 40 recorded")).to_be_visible()
        expect(page.get_by_text("42.50%")).to_be_visible()
        with page.expect_download() as download:
            page.get_by_role("link", name="Download Excel").click()
        path = directory / "activity.xlsx"
        download.value.save_as(path)
        workbook = load_workbook(path, read_only=True)
        try:
            assert workbook.active["C10"].value == 0
            assert workbook.active["C11"].value == 8.5
        finally:
            workbook.close()

        page.get_by_role("link", name="Back to subject").click()
        page.set_viewport_size({"width": 390, "height": 844})
        page.get_by_role("link", name="Demo: Group exercise").click()
        page.get_by_label("Add a group").fill("Demo group")
        page.get_by_role("button", name="Save draft").click()
        page.get_by_text("Group membership", exact=True).click()
        page.get_by_label("DEMO-001").select_option(label="Demo group")
        page.get_by_label("Demo group score").fill("7")
        page.get_by_role("button", name="Save draft").click()
        expect(page.get_by_text("1 of 1 recorded")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth === window.innerWidth")
        page.get_by_role("button", name="සිංහල").click()
        expect(page.locator("html")).to_have_attribute("lang", "si")
        expect(page.get_by_role("heading", name="ලකුණු ඇතුළත් කිරීම")).to_be_visible()
        exercise_workspace(browser, origin, password)
        browser.close()


def exercise_workspace(browser, origin, password):
    page = browser.new_page(viewport={"width": 1280, "height": 900}, color_scheme="dark")
    page.set_default_timeout(8000)
    page.goto(origin)
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    page.get_by_role("button", name="Use light theme").click()
    page.reload()
    expect(page.locator("html")).to_have_attribute("data-theme", "light")
    page.get_by_role("button", name="Use system theme").click()
    page.emulate_media(color_scheme="light")
    expect(page.locator("html")).to_have_attribute("data-theme", "light")

    page.get_by_label("Login ID").fill("demo-admin")
    page.get_by_label("Password").fill(password)
    page.get_by_role("button", name="Sign in").click()
    expect(page.get_by_role("heading", name="Dashboard")).to_be_visible()
    nav = page.get_by_role("navigation", name="Main navigation")
    expect(nav.get_by_role("link", name="Dashboard")).to_have_attribute("aria-current", "page")
    page.get_by_role("link", name="Edit profile").click()
    page.get_by_label("First name").fill("Synthetic")
    page.get_by_role("button", name="Save changes").click()
    expect(page.get_by_text("Changes saved.")).to_be_visible()
    expect(page.get_by_label("First name")).to_have_value("Synthetic")

    nav.get_by_role("link", name="Subjects").click()
    page.get_by_role("link", name="Add subject").click()
    page.get_by_label("Subject code").fill("practice")
    page.get_by_label("English name").fill("Practice")
    page.get_by_label("Sinhala name").fill("පුහුණුව")
    page.get_by_role("button", name="Save changes").click()
    expect(page.get_by_role("heading", name="Edit subject")).to_be_visible()

    nav.get_by_role("link", name="Classes").click()
    page.get_by_role("link", name="Add class").click()
    page.get_by_label("Academic year").select_option(label="2027")
    page.get_by_label("Grade").select_option(label="6")
    page.get_by_label("Section").fill("B")
    page.get_by_label("Teaching medium").select_option(label="English")
    page.get_by_role("checkbox", name="Practice").check()
    page.get_by_role("button", name="Save changes").click()
    expect(page.get_by_role("heading", name="Edit class")).to_be_visible()
    page.get_by_role("link", name="Back", exact=True).click()
    page.get_by_role("link", name="Add synthetic student").click()
    page.get_by_label("Synthetic student ID").fill("DEMO-041")
    page.get_by_role("checkbox", name="6B · 2027 / Practice").check()
    page.get_by_role("button", name="Save changes").click()
    expect(page.get_by_role("heading", name="Edit student enrolment")).to_be_visible()
    nav.get_by_role("link", name="Students").click()
    page.get_by_label("Search by synthetic ID").fill("DEMO-041")
    page.get_by_role("button", name="Search").click()
    expect(page.get_by_role("link", name="DEMO-041")).to_be_visible()
    expect(page.get_by_role("link", name="DEMO-040")).to_have_count(0)

    nav.get_by_role("link", name="Users").click()
    page.get_by_role("link", name="Add staff user").click()
    page.get_by_label("Login ID").fill("synthetic-staff")
    page.locator('[name="password1"]').fill(password)
    page.locator('[name="password2"]').fill(password)
    page.get_by_role("button", name="Save changes").click()
    expect(page.get_by_role("heading", name="Manage staff access")).to_be_visible()
    page.get_by_role("checkbox", name="6B · 2027", exact=True).check()
    page.get_by_role("checkbox", name="6B · 2027 / Practice").check()
    page.get_by_role("button", name="Save changes").click()
    expect(page.get_by_text("Changes saved.")).to_be_visible()
    expect(page.get_by_role("checkbox", name="6B · 2027", exact=True)).to_be_checked()
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.evaluate("document.documentElement.scrollWidth === window.innerWidth")


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))
    os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings"
    with TemporaryDirectory(prefix="school-browser-") as temporary:
        directory = Path(temporary)
        settings.DATABASES = {
            "default": {"ENGINE": "django.db.backends.sqlite3", "NAME": directory / "smoke.sqlite3"}
        }
        django.setup()
        password = token_urlsafe()
        try:
            call_command("migrate", verbosity=0)
            with patch(
                "apps.academics.management.commands.seed_demo.getpass", return_value=password
            ):
                call_command("seed_demo", with_admin=True)
            application = StaticFilesHandler(get_wsgi_application())
            with make_server("127.0.0.1", 0, application, handler_class=QuietHandler) as server:
                worker = Thread(target=server.serve_forever, daemon=True)
                worker.start()
                try:
                    exercise(f"http://127.0.0.1:{server.server_port}", password, directory)
                finally:
                    server.shutdown()
                    worker.join()
        finally:
            connections.close_all()
    print(
        "Browser smoke passed: marks, export, keyboard, mobile, Sinhala, themes and staff workspace."
    )


if __name__ == "__main__":
    main()
