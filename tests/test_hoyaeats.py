import json

from app.hoyaeats import parse_menu_html, MENU_COLUMNS
from app.hoyaeats import parse_menu_html, parse_nutrition, MENU_COLUMNS

FIXTURE = "tests/fixtures/menu_2026-11-30.html"


def load_fixture_menu():
    with open(FIXTURE, encoding="utf-8") as f:
        return parse_menu_html(f.read())


def test_parse_menu_html_columns_and_size():
    menu = load_fixture_menu()
    assert list(menu.columns) == MENU_COLUMNS
    assert len(menu) == 295


def test_parse_menu_html_meals():
    menu = load_fixture_menu()
    counts = menu["meal_period"].value_counts()
    assert counts["Breakfast"] == 60
    assert counts["Pre-lunch"] == 16
    assert counts["Lunch"] == 113
    assert counts["Dinner"] == 106


def test_parse_menu_html_item_details():
    menu = load_fixture_menu()
    eggs = menu[menu["name"] == "Scrambled Eggs"].iloc[0]
    assert eggs["recipe_id"] == "6774"
    assert eggs["meal_period"] == "Breakfast"
    assert eggs["meal_hours"] == "7am-10:30am"
    assert eggs["station"] == "Comfort"
    assert eggs["dietary"] == "vegetarian, made_without_gluten, halal"
    assert eggs["allergens"] == "egg, milk"


def test_parse_menu_html_pork_is_dietary():
    menu = load_fixture_menu()
    pork_items = menu[menu["dietary"].str.contains("pork")]
    assert len(pork_items) == 19


def test_parse_nutrition_scrambled_eggs():
    with open("tests/fixtures/recipe_6774.json", encoding="utf-8") as f:
        data = json.load(f)
    nutrition = parse_nutrition(data)
    assert nutrition["serving_size"] == "0.5 cup"
    assert nutrition["calories"] == 200
    assert nutrition["protein_g"] == 17
    assert nutrition["carbs_g"] == 0
    assert nutrition["fat_g"] == 13


def test_parse_nutrition_failed_lookup():
    assert parse_nutrition({"success": False}) is None