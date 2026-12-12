import json
import shutil

from app import hoyaeats
from app.hoyaeats import parse_menu_html, parse_nutrition, get_menu, MENU_COLUMNS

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


def test_get_menu_uses_todays_cache(tmp_path):
    shutil.copy("tests/fixtures/menu_2026-11-30.csv", tmp_path / "menu_2026-11-30.csv")
    menu = get_menu("2026-11-30", data_dir=tmp_path)
    assert list(menu.columns) == MENU_COLUMNS
    assert len(menu) == 301
    eggs = menu.iloc[0]
    assert eggs["recipe_id"] == "6774"
    assert eggs["calories"] == 200
    assert eggs["dietary"] == "vegetarian, made_without_gluten, halal"


# came from Claude: pytest's tmp_path and monkeypatch fixtures are not in the course notes
def test_get_menu_no_menu_posted(tmp_path, monkeypatch):
    monkeypatch.setattr(hoyaeats, "fetch_menu_html", lambda date_str: "<html></html>")
    menu = get_menu("2026-12-25", data_dir=tmp_path)
    assert menu.empty
    assert list(menu.columns) == MENU_COLUMNS
    assert not (tmp_path / "menu_2026-12-25.csv").exists()

def fake_nutrition(recipe_id):
    return {"serving_size": "1 each", "calories": 100.0, "protein_g": 5.0,
            "carbs_g": 10.0, "fat_g": 2.0}


def test_add_nutrition_retries_failed_lookups(monkeypatch):
    calls = {}

    def flaky_fetch(recipe_id):
        # every recipe fails on its first try, like the site refusing a quick request
        calls[recipe_id] = calls.get(recipe_id, 0) + 1
        if calls[recipe_id] == 1:
            raise ValueError("refused")
        return fake_nutrition(recipe_id)

    monkeypatch.setattr(hoyaeats, "fetch_nutrition", flaky_fetch)
    monkeypatch.setattr(hoyaeats.time, "sleep", lambda seconds: None)
    menu = hoyaeats.add_nutrition(load_fixture_menu())
    assert menu["calories"].notna().all()
    assert (menu["serving_size"] == "1 each").all()


def test_get_menu_fills_gaps_in_todays_cache(tmp_path, monkeypatch):
    shutil.copy("tests/fixtures/menu_2026-11-30.csv", tmp_path / "menu_2026-11-30.csv")
    cached = get_menu("2026-11-30", data_dir=tmp_path)
    cached.loc[cached["meal_period"] == "Dinner", ["serving_size", "calories", "protein_g", "carbs_g", "fat_g"]] = None
    cached.to_csv(tmp_path / "menu_2026-11-30.csv", index=False)

    monkeypatch.setattr(hoyaeats, "fetch_nutrition", fake_nutrition)
    monkeypatch.setattr(hoyaeats.time, "sleep", lambda seconds: None)
    menu = get_menu("2026-11-30", data_dir=tmp_path)
    assert menu["calories"].notna().all()

    saved_again = get_menu("2026-11-30", data_dir=tmp_path)
    assert saved_again["calories"].notna().all()


def test_get_menu_only_hydrates_active_meal(
    tmp_path, monkeypatch
):
    """Breakfast must not fetch Lunch nutrition."""
    import pandas as pd

    sample = pd.DataFrame([
        {
            "recipe_id": "101",
            "name": "Breakfast Eggs",
            "meal_period": "Breakfast",
            "meal_hours": "7am-10:30am",
            "station": "Comfort",
            "dietary": "vegetarian",
            "allergens": "egg",
        },
        {
            "recipe_id": "202",
            "name": "Lunch Broccoli",
            "meal_period": "Lunch",
            "meal_hours": "11am-4pm",
            "station": "Vegetables",
            "dietary": "vegan",
            "allergens": "",
        },
    ], columns=MENU_COLUMNS)

    calls = []
    downloads = []

    def fake_html(date_str):
        downloads.append(date_str)
        return "<sample menu>"

    def fake_recipe(recipe_id):
        calls.append(str(recipe_id))
        return fake_nutrition(recipe_id)

    monkeypatch.setattr(
        hoyaeats, "fetch_menu_html", fake_html
    )
    monkeypatch.setattr(
        hoyaeats, "parse_menu_html",
        lambda html: sample.copy()
    )
    monkeypatch.setattr(
        hoyaeats, "fetch_nutrition_with_retries",
        fake_recipe
    )
    monkeypatch.setattr(
        hoyaeats.time, "sleep",
        lambda seconds: None
    )

    breakfast = get_menu(
        "2026-12-09",
        data_dir=tmp_path,
        meal="Breakfast",
    )

    assert calls == ["101"]
    assert len(breakfast) == 2

    assert breakfast.loc[
        breakfast["recipe_id"] == "101",
        "calories"
    ].notna().all()

    assert breakfast.loc[
        breakfast["recipe_id"] == "202",
        "calories"
    ].isna().all()

    assert (
        tmp_path / "menu_2026-12-09.csv"
    ).exists()

    lunch = get_menu(
        "2026-12-09",
        data_dir=tmp_path,
        meal="Lunch",
    )

    assert calls == ["101", "202"]
    assert lunch["calories"].notna().all()
    assert len(downloads) == 1


def test_menu_cache_survives_failed_nutrition_lookup(
    tmp_path, monkeypatch
):
    """Preserve the menu when a nutrition lookup fails."""
    import pandas as pd

    sample = pd.DataFrame([{
        "recipe_id": "301",
        "name": "Breakfast Food",
        "meal_period": "Breakfast",
        "meal_hours": "7am-10:30am",
        "station": "Comfort",
        "dietary": "",
        "allergens": "",
    }], columns=MENU_COLUMNS)

    downloads = []

    def fake_html(date_str):
        downloads.append(date_str)
        return "<sample>"

    monkeypatch.setattr(
        hoyaeats, "fetch_menu_html", fake_html
    )
    monkeypatch.setattr(
        hoyaeats, "parse_menu_html",
        lambda html: sample.copy()
    )
    monkeypatch.setattr(
        hoyaeats, "fetch_nutrition_with_retries",
        lambda recipe_id: None
    )
    monkeypatch.setattr(
        hoyaeats.time, "sleep",
        lambda seconds: None
    )

    first = get_menu(
        "2026-12-09",
        data_dir=tmp_path,
        meal="Breakfast",
    )

    assert first["calories"].isna().all()
    assert (
        tmp_path / "menu_2026-12-09.csv"
    ).exists()

    # Pretend the failed lookup happened two hours ago, so it is retried.
    failed_file = tmp_path / "failed_2026-12-09.csv"
    failed = hoyaeats.read_failed_lookups(failed_file)
    hoyaeats.save_failed_lookups(
        {recipe_id: failed_at - 2 * 60 * 60 for recipe_id, failed_at in failed.items()},
        failed_file,
    )

    monkeypatch.setattr(
        hoyaeats,
        "fetch_nutrition_with_retries",
        fake_nutrition,
    )

    second = get_menu(
        "2026-12-09",
        data_dir=tmp_path,
        meal="Breakfast",
    )

    assert second["calories"].notna().all()
    assert len(downloads) == 1




def test_failed_lookup_not_retried_on_every_load(tmp_path, monkeypatch):
    """A recipe whose lookup failed is skipped on the next load, then retried after an hour."""
    shutil.copy("tests/fixtures/menu_2026-11-30.csv", tmp_path / "menu_2026-11-30.csv")
    cached = get_menu("2026-11-30", data_dir=tmp_path)
    cached.loc[cached["recipe_id"] == cached["recipe_id"].iloc[0],
               ["serving_size", "calories", "protein_g", "carbs_g", "fat_g"]] = None
    cached.to_csv(tmp_path / "menu_2026-11-30.csv", index=False)

    lookups = []

    def failing_fetch(recipe_id):
        lookups.append(recipe_id)
        return None

    monkeypatch.setattr(hoyaeats, "fetch_nutrition_with_retries", failing_fetch)
    monkeypatch.setattr(hoyaeats.time, "sleep", lambda seconds: None)

    get_menu("2026-11-30", data_dir=tmp_path)
    assert len(lookups) == 1

    get_menu("2026-11-30", data_dir=tmp_path)
    assert len(lookups) == 1  # skipped: it failed less than an hour ago

    real_time = hoyaeats.time.time
    monkeypatch.setattr(hoyaeats.time, "time", lambda: real_time() + 2 * 60 * 60)
    get_menu("2026-11-30", data_dir=tmp_path)
    assert len(lookups) == 2  # retried after the hour passed
