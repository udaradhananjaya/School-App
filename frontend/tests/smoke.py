"""Exercise the local demo in a real browser without using the developer's database."""

import os
import re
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
        expect(page.locator("canvas.constellation[data-multicolour]")).to_be_visible()
        page.get_by_label("Login ID").fill("demo-teacher")
        page.get_by_label("Password").fill(password)
        expect(page.get_by_role("button", name="Sign in")).to_have_css("display", "inline-flex")
        page.get_by_role("button", name="Sign in").click()
        expect(page.get_by_role("heading", name="Edit profile")).to_be_visible()
        page.get_by_role("link", name="Dashboard").click()
        expect(page.locator("canvas.constellation:not([data-multicolour])")).to_be_visible()
        expect(page.get_by_text("Welcome, demo-teacher!")).to_be_visible()
        page.get_by_role("link", name="Mathematics").click()
        page.get_by_role("link", name="Demo: Individual exercise").click()
        expect(page.locator("canvas.constellation")).to_have_count(0)
        scores = page.locator("[data-score]")
        expect(scores).to_have_count(40)
        expect(scores.nth(0)).to_have_attribute("inputmode", "decimal")
        expect(scores.nth(0)).to_have_attribute("enterkeyhint", "next")
        scores.nth(0).fill("000.0000")
        scores.nth(0).press("Enter")
        expect(scores.nth(1)).to_be_focused()
        scores.nth(1).fill("08.5000")
        expect(page.get_by_text("Unsaved changes")).to_be_visible()
        page.get_by_role("button", name="Save draft").click()
        expect(page.get_by_text("Draft saved.")).to_be_visible()
        expect(scores.nth(0)).to_have_value("0")
        expect(scores.nth(1)).to_have_value("8.5")
        page.set_viewport_size({"width": 390, "height": 844})
        scores.nth(0).focus()
        page.get_by_role("button", name="Next score").click()
        expect(scores.nth(1)).to_be_focused()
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
        page.get_by_role("checkbox", name="Select DEMO-001").check()
        page.get_by_role("checkbox", name="Select DEMO-002").check()
        page.get_by_label("Target group").select_option(label="Demo group")
        page.get_by_role("button", name="Assign selected students").click()
        expect(
            page.get_by_text("Group assignments updated. Save the draft to keep them.")
        ).to_be_visible()
        for student in ("DEMO-001", "DEMO-002"):
            expect(page.get_by_role("combobox", name=student)).to_have_value(
                page.get_by_label("Target group").input_value()
            )
        page.get_by_label("Demo group score").fill("7")
        page.get_by_role("button", name="Save draft").click()
        expect(page.get_by_text("1 of 1 recorded")).to_be_visible()
        page.get_by_label("Add a group").fill("Unscored group")
        page.get_by_role("button", name="Save draft").click()
        page.get_by_label("Add a group").fill("Another unscored group")
        page.get_by_role("button", name="Save draft").click()
        page.get_by_text("Group membership", exact=True).click()
        expect(page.get_by_role("checkbox", name="Select DEMO-001")).to_have_count(0)
        expect(page.get_by_role("combobox", name="DEMO-002")).to_be_disabled()
        expect(page.get_by_role("checkbox", name="Select DEMO-003")).to_be_visible()
        select_all = page.get_by_role("checkbox", name="Select all eligible students")
        select_all.check()
        expect(page.locator("[data-member-pick]:checked")).to_have_count(38)
        select_all.uncheck()
        expect(page.locator("[data-member-pick]:checked")).to_have_count(0)
        select_all.check()
        random_assign = page.get_by_role("button", name="Randomly assign selected")
        expect(random_assign).to_have_css("background-color", "rgb(101, 64, 164)")
        random_assign.click()
        group_sizes = """
            selects => selects.map(select => select.value).reduce((sizes, value) => {
                sizes[value] = (sizes[value] || 0) + 1;
                return sizes;
            }, {})
        """
        editable_members = page.locator("[data-member] select:not(:disabled)")
        assert sorted(editable_members.evaluate_all(group_sizes).values()) == [19, 19]
        expect(select_all).not_to_be_checked()
        page.get_by_role("button", name="Save draft").click()
        page.get_by_text("Group membership", exact=True).click()
        assert sorted(editable_members.evaluate_all(group_sizes).values()) == [19, 19]
        expect(page.get_by_role("combobox", name="DEMO-002")).to_be_disabled()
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
    expect(page).to_have_title("School Management System")
    expect(page.get_by_role("link", name="School Management System")).to_be_visible()
    favicon = page.locator('link[rel="icon"]').get_attribute("href")
    expect(page.locator(".brand-mark use")).to_have_attribute("href", f"{favicon}#school-cap")
    icon = page.request.get(origin + favicon).text()
    assert 'fill="#1fe045"' in icon and 'fill="#ff0000"' in icon
    expect(page.locator('link[href*="/static/school.css"]')).to_have_attribute(
        "href", re.compile(r"/static/school\.css\?v=[a-f0-9]{16}$")
    )
    expect(page.locator('link[href*="/static/workspace.css"]')).to_have_attribute(
        "href", re.compile(r"/static/workspace\.css\?v=[a-f0-9]{16}$")
    )
    for width in (320, 1280, 1920):
        page.set_viewport_size({"width": width, "height": 900})
        dialog = page.locator(".login").bounding_box()
        assert abs((dialog["x"] + dialog["width"] / 2) - width / 2) <= 1
        assert page.evaluate("document.documentElement.scrollWidth === window.innerWidth")
    page.set_viewport_size({"width": 1280, "height": 900})
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    page.emulate_media(color_scheme="light")
    expect(page.locator("html")).to_have_attribute("data-theme", "light")

    page.get_by_label("Login ID").fill("demo-admin")
    page.get_by_label("Password").fill(password)
    page.get_by_role("button", name="Sign in").click()
    expect(page.get_by_role("heading", name="Edit profile")).to_be_visible()
    page.get_by_label("First name").fill("Synthetic")
    page.get_by_label("Address").fill("41 Demo Lane")
    page.get_by_label("Phone number").fill("+94 000 000 000")
    page.get_by_label("Staff ID number").fill("DEMO-STAFF-01")
    page.get_by_role("button", name="Save changes").click()
    expect(page.get_by_text("Changes saved.")).to_be_visible()
    page.get_by_role("link", name="Dashboard").click()
    expect(page.get_by_role("heading", name="Dashboard")).to_be_visible()
    expect(page.get_by_text("Welcome, Synthetic!")).to_be_visible()
    offerings = page.locator(".class-offerings").first
    expect(offerings.locator("ul")).not_to_be_visible()
    offerings.locator("summary").click()
    expect(offerings.get_by_role("link", name="Mathematics")).to_be_visible()
    offerings.locator("summary").click()
    expect(page.locator(".metric-card").first).to_have_css("border-radius", "16px")
    welcome = page.locator(".dashboard-welcome")
    expect(welcome).to_have_css("animation-name", "welcome-in")
    page.emulate_media(reduced_motion="reduce")
    expect(welcome).to_have_css("animation-name", "none")
    sidebar = page.locator(".sidebar")
    content = page.get_by_role("main")
    for width in (320, 768, 1280, 1920, 2560):
        page.set_viewport_size({"width": width, "height": 900})
        assert page.evaluate("document.documentElement.scrollWidth === window.innerWidth")
        sidebar_box = sidebar.bounding_box()
        content_box = content.bounding_box()
        assert sidebar_box["x"] == 0
        if width < 768:
            assert content_box["y"] >= sidebar_box["y"] + sidebar_box["height"] - 1
        else:
            assert content_box["x"] == sidebar_box["width"]
    page.emulate_media(color_scheme="dark")
    expect(page.get_by_role("link", name="Dashboard", exact=True)).to_have_css(
        "color", "rgb(255, 155, 165)"
    )
    page.set_viewport_size({"width": 1280, "height": 900})
    nav = page.get_by_role("navigation", name="Main navigation")
    expect(nav.get_by_role("link", name="Dashboard")).to_have_attribute("aria-current", "page")
    nav.get_by_role("link", name="Settings").click()
    expect(page.get_by_role("heading", name="Settings")).to_be_visible()
    expect(page.locator('select[name="accent_preference"] option')).to_have_count(11)
    page.get_by_label("Theme", exact=False).select_option(label="Light")
    page.get_by_label("Accent color").select_option(label="Blue")
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    page.get_by_role("button", name="Save settings").click()
    expect(page.get_by_text("Changes saved.")).to_be_visible()
    expect(page.locator("html")).to_have_attribute("data-theme", "light")
    expect(page.locator("html")).to_have_attribute("data-accent", "blue")
    nav.get_by_role("link", name="Dashboard").click()
    expect(nav.get_by_role("link", name="Dashboard")).to_have_css("color", "rgb(34, 86, 163)")
    assert (
        page.locator(".brand-mark").evaluate(
            "element => getComputedStyle(element).getPropertyValue('--school-cap-color').trim()"
        )
        == "#2256a3"
    )
    page.reload()
    expect(page.locator("html")).to_have_attribute("data-accent", "blue")
    page.get_by_role("link", name="Edit profile").click()
    page.get_by_label("First name").fill("Synthetic")
    page.get_by_role("button", name="Save changes").click()
    expect(page.get_by_text("Changes saved.")).to_be_visible()
    expect(page.get_by_label("First name")).to_have_value("Synthetic")

    nav.get_by_role("link", name="Subjects").click()
    expect(page.get_by_role("table")).to_have_count(1)
    expect(page.get_by_role("link", name="Add subject")).to_have_css(
        "background-color", "rgb(6, 100, 87)"
    )
    page.get_by_label("Search by name or code").fill("mathematics")
    page.get_by_role("button", name="Search").click()
    expect(page.get_by_role("table").get_by_role("link", name="6A · 2027")).to_be_visible()
    page.get_by_role("columnheader", name="Subject code").get_by_role("link").click()
    expect(page.get_by_role("columnheader", name="Subject code")).to_have_attribute(
        "aria-sort", "ascending"
    )
    page.get_by_role("link", name="Add subject").click()
    page.get_by_label("Subject code").fill("practice")
    page.get_by_label("English name").fill("Practice")
    page.get_by_label("Sinhala name").fill("පුහුණුව")
    page.get_by_role("button", name="Save changes").click()
    expect(page.get_by_role("heading", name="Edit subject")).to_be_visible()
    page.get_by_label("Subject code").fill("PRACTICE01")
    page.get_by_role("button", name="Save changes").click()
    expect(page.get_by_text("Changes saved.")).to_be_visible()
    expect(page.get_by_label("Subject code")).to_have_value("PRACTICE01")

    nav.get_by_role("link", name="Classes").click()
    add_class = page.get_by_role("link", name="Add class")
    expect(add_class).to_have_css("background-color", "rgb(6, 100, 87)")
    page.get_by_label("Search classes").fill("6A")
    page.get_by_role("button", name="Search").click()
    expect(page.get_by_role("table").get_by_role("link", name="6A", exact=True)).to_be_visible()
    page.get_by_role("columnheader", name="Active students").get_by_role("link").click()
    expect(page.get_by_role("columnheader", name="Active students")).to_have_attribute(
        "aria-sort", "ascending"
    )
    add_class.click()
    page.get_by_label("Academic year").select_option(label="2027")
    expect(page.get_by_label("Grade").locator("option").last).to_have_text("13")
    page.get_by_label("Grade").select_option(label="6")
    page.get_by_label("Section").fill("b")
    page.get_by_label("Teaching medium").select_option(label="Sinhala")
    page.get_by_role("checkbox", name="Practice").check()
    page.get_by_role("button", name="Save changes").click()
    expect(page.get_by_role("heading", name="Edit class")).to_be_visible()
    expect(page.get_by_label("Section")).to_have_value("B")
    expect(page.locator('select[name="medium"] option:checked')).to_have_text("Sinhala")
    nav.get_by_role("link", name="Students").click()
    add_student = page.get_by_role("link", name="Add student", exact=True)
    expect(add_student).to_have_css("background-color", "rgb(6, 100, 87)")
    add_student.click()
    page.locator('select[name="school_class"]').select_option(
        label="6B · 2027 · Synthetic demonstration school"
    )
    page.get_by_label("Synthetic student ID").fill("DEMO-041")
    page.get_by_role("checkbox", name="6B · 2027 / Practice").check()
    page.get_by_role("button", name="Save changes").click()
    expect(page.get_by_role("heading", name="Edit student enrolment")).to_be_visible()
    nav.get_by_role("link", name="Students").click()
    page.get_by_label("Search by synthetic ID").fill("DEMO-041")
    page.get_by_role("button", name="Search").click()
    expect(page.get_by_role("link", name="DEMO-041")).to_be_visible()
    expect(page.get_by_role("link", name="DEMO-040")).to_have_count(0)
    page.get_by_role("columnheader", name="Student").get_by_role("link").click()
    expect(page.get_by_role("columnheader", name="Student")).to_have_attribute(
        "aria-sort", "descending"
    )
    page.get_by_role("link", name="DEMO-041").click()
    page.get_by_role("link", name="Transfer student").click()
    page.get_by_label("Destination class").select_option(
        label="6A · 2027 · Synthetic demonstration school"
    )
    page.get_by_role("button", name="Save changes").click()
    expect(page.get_by_role("heading", name="Class enrolment history")).to_be_visible()

    nav.get_by_role("link", name="Users").click()
    add_staff = page.get_by_role("link", name="Add staff user")
    expect(add_staff).to_have_css("background-color", "rgb(6, 100, 87)")
    add_staff.click()
    require_change = page.get_by_role("checkbox", name="Require a password change at first sign-in")
    expect(require_change).not_to_be_checked()
    require_change.check()
    page.get_by_label("Login ID").fill("synthetic-staff")
    page.locator('[name="password1"]').fill(password)
    page.locator('[name="password2"]').fill(password)
    page.get_by_role("button", name="Save changes").click()
    expect(page.get_by_role("heading", name="Manage staff access")).to_be_visible()
    expect(page.get_by_role("checkbox", name="6B · 2027", exact=True)).not_to_be_visible()
    page.get_by_text("Primary class assignments", exact=True).click()
    page.get_by_text("Subject teaching assignments", exact=True).click()
    page.get_by_role("checkbox", name="6B · 2027", exact=True).check()
    expect(page.locator("#id_classes_options label").first).to_have_text("6B · 2027")
    class_filter = page.locator("#id_classes_filter")
    class_filter.fill("no-such-class")
    expect(page.get_by_role("status").filter(has_text="No matching choices.")).to_be_visible()
    class_filter.press("Enter")
    expect(page.get_by_role("heading", name="Manage staff access")).to_be_visible()
    offering_filter = page.locator("#id_offerings_filter")
    offering_filter.fill("practice 6b")
    expect(page.get_by_role("checkbox", name="6A · 2027 / Mathematics")).not_to_be_visible()
    page.get_by_role("checkbox", name="6B · 2027 / Practice").check()
    expect(page.locator("#id_offerings_options label").first).to_have_text("6B · 2027 / Practice")
    page.get_by_role("button", name="Save changes").click()
    expect(page.get_by_text("Changes saved.")).to_be_visible()
    page.get_by_text("Primary class assignments", exact=True).click()
    expect(page.get_by_role("checkbox", name="6B · 2027", exact=True)).to_be_checked()
    expect(page.locator("#id_classes_options label").first).to_have_text("6B · 2027")
    page.get_by_text("Subject teaching assignments", exact=True).click()
    expect(page.locator("#id_offerings_options label").first).to_have_text("6B · 2027 / Practice")
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.evaluate("document.documentElement.scrollWidth === window.innerWidth")

    staff_page = browser.new_page()
    staff_page.goto(origin)
    staff_page.get_by_label("Login ID").fill("synthetic-staff")
    staff_page.get_by_label("Password").fill(password)
    staff_page.get_by_role("button", name="Sign in").click()
    expect(staff_page.get_by_role("heading", name="Change password")).to_be_visible()
    replacement = token_urlsafe()
    staff_page.locator('[name="old_password"]').fill(password)
    staff_page.locator('[name="new_password1"]').fill(replacement)
    staff_page.locator('[name="new_password2"]').fill(replacement)
    staff_page.get_by_role("button", name="Change password").click()
    expect(staff_page.get_by_role("heading", name="Edit profile")).to_be_visible()
    staff_page.get_by_label("First name").fill("Demo Staff")
    staff_page.get_by_label("Staff ID number").fill("DEMO-STAFF-02")
    staff_page.get_by_role("button", name="Save changes").click()
    expect(staff_page.get_by_text("Changes saved.")).to_be_visible()
    staff_page.get_by_role("link", name="Dashboard").click()
    expect(staff_page.get_by_role("heading", name="Dashboard")).to_be_visible()

    nav.get_by_role("link", name="Users").click()
    page.get_by_label("Search by name or login ID").fill("Demo Staff")
    page.get_by_role("button", name="Search").click()
    page.get_by_role("columnheader", name="Login ID").get_by_role("link").click()
    expect(page.get_by_role("columnheader", name="Login ID")).to_have_attribute(
        "aria-sort", "descending"
    )
    page.get_by_role("link", name="synthetic-staff", exact=True).click()
    expect(page.get_by_text("DEMO-STAFF-02")).to_be_visible()
    page.get_by_role("link", name="Delete staff user").click()
    page.get_by_role("checkbox", name="I confirm removing this staff account.").check()
    page.get_by_role("button", name="Delete staff user").click()
    expect(page.get_by_text("Staff account removed.")).to_be_visible()
    expect(page.get_by_role("link", name="synthetic-staff", exact=True)).to_have_count(0)

    nav.get_by_role("link", name="Activity log").click()
    page.get_by_label("Search by name, action or ID").fill("staff archived")
    page.get_by_label("Event type").select_option(label="Saved changes")
    page.get_by_role("button", name="Search").click()
    expect(page.get_by_role("cell", name="Staff archived")).to_be_visible()
    expect(staff_page.get_by_role("link", name="Activity log")).to_have_count(0)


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
