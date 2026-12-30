import os
from pathlib import Path

from django.contrib.auth.models import Permission
from playwright.sync_api import expect, sync_playwright
from urls import PermissionForm


def test_initial_choices(db, django_assert_num_queries):
    item = Permission.objects.get(codename="change_user")
    form = PermissionForm(initial={"permission": item})
    with django_assert_num_queries(1):
        html = str(form["permission"])
    assert f'value="{item.pk}" selected>Can change user</option>' in html
    assert html.count("<option") == 2
    invalid = PermissionForm({"permission": "invalid"})
    assert not invalid.is_valid()
    assert str(invalid["permission"]).count("<option") == 1


def test_record_picker(live_server):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 860, "height": 760})
        assert page.goto(live_server.url).ok
        select = page.get_by_role("combobox", name="Permission")
        search = page.get_by_role("searchbox", name="Find a permission")
        select.click()
        expect(search).to_be_focused()
        results = page.locator(".record-picker-choices button")
        expect(results).to_have_count(5)
        first = results.all_text_contents()[1:]
        page.get_by_role("button", name="More results").press("Enter")
        expect(results.nth(1)).not_to_have_text(first[0])
        assert set(first).isdisjoint(results.all_text_contents())
        if output := os.environ.get("SCREENSHOT_DIR"):
            page.screenshot(path=Path(output) / "more.png", clip={"x": 0, "y": 0, "width": 552, "height": 422})
        search.fill("user")
        expect(results).to_have_count(4)
        search.press("ArrowDown")
        expect(results.first).to_be_focused()
        if output:
            page.screenshot(path=Path(output) / "search.png", clip={"x": 0, "y": 0, "width": 552, "height": 360})
        page.get_by_role("button", name="Can change user").click()
        page.get_by_role("button", name="View", exact=True).click()
        expect(page.get_by_text("auth.change_user")).to_be_visible()
        if output:
            page.screenshot(path=Path(output) / "selected.png", clip={"x": 0, "y": 0, "width": 552, "height": 292})
        select.press("ArrowDown")
        search.fill("group")
        page.get_by_role("button", name="Can view group").click()
        page.get_by_role("button", name="Reset").click()
        expect(select.locator("option:checked")).to_have_text("Can change user")

        mobile = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        assert mobile.goto(live_server.url).ok
        menu = mobile.get_by_role("combobox")
        menu.tap()
        expect(mobile.get_by_role("searchbox")).to_be_hidden()
        mobile.keyboard.press("Escape")
        menu.select_option(label="Find a permission…")
        mobile.get_by_role("searchbox").fill("user")
        mobile.get_by_role("button", name="Can change user").tap()
        mobile.get_by_role("button", name="View", exact=True).tap()
        expect(mobile.get_by_text("auth.change_user")).to_be_visible()
        browser.close()
