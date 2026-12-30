import os
import re
from pathlib import Path

import pytest
from parks.models import Location, Park
from playwright.sync_api import expect, sync_playwright
from urls import ParkForm


@pytest.fixture
def parks(db):
    # Keep the NPS listings local so the browser test can paginate offline.
    # https://www.nps.gov/state/co/index.htm and https://www.nps.gov/state/ut/index.htm
    Park.objects.bulk_create(
        Park(name=name, state=state, code=code)
        for name, state, code in [
            ("Arches", "Utah", "arch"),
            ("Black Canyon of the Gunnison", "Colorado", "blca"),
            ("Bryce Canyon", "Utah", "brca"),
            ("Canyonlands", "Utah", "cany"),
            ("Capitol Reef", "Utah", "care"),
            ("Great Sand Dunes", "Colorado", "grsa"),
            ("Mesa Verde", "Colorado", "meve"),
            ("Rocky Mountain", "Colorado", "romo"),
            ("Zion", "Utah", "zion"),
        ]
    )


def test_initial_choices(parks, django_assert_num_queries):
    item = Park.objects.get(name="Mesa Verde")
    form = ParkForm(initial={"park": item})
    with django_assert_num_queries(1):
        html = str(form["park"])
    assert f'value="{item.pk}" selected>Mesa Verde</option>' in html
    assert html.count("<option") == 2
    invalid = ParkForm({"park": "invalid"})
    assert not invalid.is_valid()
    assert str(invalid["park"]).count("<option") == 1


def test_record_picker(live_server, parks):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 860, "height": 760})
        assert page.goto(live_server.url).ok
        select = page.get_by_role("combobox", name="Park")
        search = page.get_by_role("searchbox", name="Find a park")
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
        search.fill("Colorado")
        expect(results).to_have_count(4)
        search.press("ArrowDown")
        expect(results.first).to_be_focused()
        if output:
            page.screenshot(path=Path(output) / "search.png", clip={"x": 0, "y": 0, "width": 552, "height": 360})
        page.get_by_role("button", name="Mesa Verde").click()
        page.get_by_role("button", name="View", exact=True).click()
        expect(page.get_by_role("link", name="Visit Mesa Verde National Park")).to_be_visible()
        expect(page.get_by_role("link")).to_have_attribute("href", "https://www.nps.gov/meve/")
        if output:
            page.screenshot(path=Path(output) / "selected.png", clip={"x": 0, "y": 0, "width": 552, "height": 292})
        select.press("ArrowDown")
        search.fill("Arches")
        page.get_by_role("button", name="Arches").click()
        page.get_by_role("button", name="Reset").click()
        expect(select.locator("option:checked")).to_have_text("Mesa Verde")

        mobile = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        assert mobile.goto(live_server.url).ok
        menu = mobile.get_by_role("combobox")
        menu.tap()
        expect(mobile.get_by_role("searchbox")).to_be_hidden()
        mobile.keyboard.press("Escape")
        menu.select_option(label="Find a park…")
        mobile.get_by_role("searchbox").fill("Colorado")
        mobile.get_by_role("button", name="Mesa Verde").tap()
        mobile.get_by_role("button", name="View", exact=True).tap()
        expect(mobile.get_by_role("link", name="Visit Mesa Verde National Park")).to_be_visible()
        browser.close()


@pytest.mark.django_db
def test_tree_picker_pages():
    colorado = Location.objects.create(name="Colorado")
    mesa = Location.objects.create(name="Mesa Verde", parent=colorado)
    rocky = Location.objects.create(name="Rocky Mountain", parent=colorado)
    Location.objects.create(name="Utah")

    locations = Location.objects.all()
    matches = locations.matching_name("Colorado / Mesa")
    assert locations.picker_page(matches=matches, limit=20) == [{"id": str(mesa.pk), "name": "Colorado / Mesa Verde"}]
    first = locations.picker_results(term="", matches=locations, limit=2)
    assert [row["name"] for row in first["choices"]] == ["Colorado", "Colorado / Mesa Verde"]
    last = locations.picker_results(term="", matches=locations, limit=2, after=first["next"])
    assert last["choices"][0] == {"id": str(rocky.pk), "name": "Colorado / Rocky Mountain"}
    assert last["next"] == ""
    with pytest.raises(ValueError):
        locations.picker_results(term="Rocky", matches=locations.matching_name("Rocky"), after=first["next"])

    # A readable child can have a private parent. Its label must omit that ancestor.
    visible = locations.exclude(pk=colorado.pk)
    assert visible.picker_page(limit=1)[0]["name"] == "Mesa Verde"


@pytest.mark.django_db
def test_tree_paths_and_visibility(django_assert_num_queries):
    colorado = Location.objects.create(name="Colorado")
    mesa = Location.objects.create(name="Mesa Verde", parent=colorado)
    cliff = Location.objects.create(name="Cliff Palace", parent=mesa)
    rocky = Location.objects.create(name="Rocky Mountain", position=1, parent=colorado)

    with django_assert_num_queries(1):
        tree = Location.ordered_tree()
    assert [(row.level, row.has_children) for row in tree] == [(0, True), (1, True), (2, False), (1, False)]
    with django_assert_num_queries(0):
        assert Location.path_choices(row for row in tree if row.pk == cliff.pk) == [(cliff.pk, "Colorado / Mesa Verde / Cliff Palace")]
    assert Location.path_choices() == [(row.pk, row.path_label) for row in tree]
    assert [row.pk for row in Location.ordered_tree(path_pattern=re.compile("Verde /"))] == [cliff.pk]
    assert Location.subtree_ids(str(mesa.pk)) == {mesa.pk, cliff.pk}
    assert Location.ancestor_map([cliff]) == {item.pk: item for item in (colorado, mesa, cliff)}
    visible = Location.objects.exclude(pk=colorado.pk)
    assert Location.picker_choices([cliff], visible=visible) == [{"id": str(cliff.pk), "name": "Mesa Verde / Cliff Palace"}]

    # A private ancestor hides descendants unless the viewer can enter the branch directly.
    assert Location.ordered_tree(visible, granted=set()) == []
    branch = Location.ordered_tree([mesa, cliff, rocky], granted={mesa.pk, cliff.pk})
    assert [(row.path_label, row.parent_id) for row in branch] == [("Mesa Verde", None), ("Mesa Verde / Cliff Palace", mesa.pk)]
    assert mesa.parent_id == colorado.pk
    assert not mesa.has_cycle()
    colorado.parent = cliff
    assert colorado.has_cycle()


def test_location_picker(live_server, parks):
    for state in Park.objects.values_list("state", flat=True).distinct():
        parent = Location.objects.create(name=state)
        Location.objects.bulk_create(Location(name=park.name, parent=parent) for park in Park.objects.filter(state=state))

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 860, "height": 760})
        assert page.goto(live_server.url + "/locations/").ok
        select = page.get_by_role("combobox", name="Park")
        select.click()
        page.get_by_role("searchbox").fill("Colorado / Mesa")
        page.get_by_role("button", name="Colorado / Mesa Verde").click()
        page.get_by_role("button", name="View", exact=True).click()
        expect(page.get_by_role("link", name="Visit Mesa Verde National Park")).to_be_visible()
        expect(select.locator("option:checked")).to_have_text("Colorado / Mesa Verde")
        if output := os.environ.get("SCREENSHOT_DIR"):
            page.screenshot(path=Path(output) / "path.png", clip={"x": 0, "y": 0, "width": 552, "height": 292})
        browser.close()
