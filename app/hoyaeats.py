"""Reads The Table at Leo's menu and nutrition facts from hoyaeats.com."""

import re  # came from Claude: regular expressions (the re module) are not in the course notes
import time

import pandas as pd
import requests
from bs4 import BeautifulSoup

import os
from datetime import date, datetime


MENU_COLUMNS = ["recipe_id", "name", "meal_period", "meal_hours", "station",
                "dietary", "allergens", "serving_size",
                "calories", "protein_g", "carbs_g", "fat_g"]

MENU_URL = "https://www.hoyaeats.com/locations/fresh-food-company/"
NUTRITION_COLUMNS = ["serving_size", "calories", "protein_g", "carbs_g", "fat_g"]
MACRO_COLUMNS = ["calories", "protein_g", "carbs_g", "fat_g"]
RECIPE_URL = "https://www.hoyaeats.com/wp-content/themes/nmc_dining/ajax-content/recipe.php"

# came from Claude: custom request headers are not in the course notes
HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "X-Requested-With": "XMLHttpRequest",  # the same kind of request the menu page makes
    "Referer": MENU_URL,
}
def parse_menu_html(html):
    """Turns a hoyaeats menu page into a DataFrame of menu items (nutrition columns left empty)."""
    soup = BeautifulSoup(html, "html.parser")
    meal_panels = soup.find_all("div", role="tabpanel")
    rows = []

    for panel in meal_panels:
        meal_button = soup.find(id=panel["aria-labelledby"])
        meal_label = meal_button.get_text(strip=True)
        meal_period, meal_hours = meal_label.split(" (")
        meal_hours = meal_hours.rstrip(")")

        for station_div in panel.find_all("div", class_="menu-station"):
            station = station_div.find("button").get_text(strip=True)

            for item in station_div.find_all("a", attrs={"data-recipe": True}):
                dietary = []
                allergens = []
                for css_class in item.get("class", []):
                    if css_class.startswith("prop-"):
                        dietary.append(css_class.replace("prop-", ""))
                    elif css_class.startswith("allergen-has_"):
                        allergens.append(css_class.replace("allergen-has_", ""))

                rows.append({
                    "recipe_id": item["data-recipe"],
                    "name": item.get_text(strip=True),
                    "meal_period": meal_period,
                    "meal_hours": meal_hours,
                    "station": station,
                    "dietary": ", ".join(dietary),
                    "allergens": ", ".join(allergens),
                })

    return pd.DataFrame(rows, columns=MENU_COLUMNS)

def first_number(text):
    """Returns the first number in a piece of text, like 13.0 from 'Total Fat 13 g'."""
    match = re.search(r"(\d+\.?\d*)", text)
    return float(match.group(1)) if match else None


def parse_nutrition(data):
    """Turns one recipe.php response (a dict) into serving size and macros.
    Returns None if the site says the lookup failed."""
    if not data.get("success"):
        return None

    label = BeautifulSoup(data["html"], "html.parser")
    nutrition = {"serving_size": None, "calories": None,
                 "protein_g": None, "carbs_g": None, "fat_g": None}

    for row in label.find_all("tr"):
        text = row.get_text(" ", strip=True)
        lower = text.lower()

        if lower.startswith("amount per serving"):
            nutrition["serving_size"] = text.replace("Amount Per Serving", "").strip()
        elif lower.startswith("calories") and "from" not in lower:
            nutrition["calories"] = first_number(text)
        elif lower.startswith("total fat"):
            nutrition["fat_g"] = first_number(text)
        elif lower.startswith("total carbohydrate"):
            nutrition["carbs_g"] = first_number(text)
        elif lower.startswith("protein"):
            nutrition["protein_g"] = first_number(text)

    return nutrition

def fetch_menu_html(date_str):
    """Downloads the menu page for a date like '2026-11-30' and returns its HTML text."""
    response = requests.get(MENU_URL, params={"date": date_str}, headers=HEADERS, timeout=15)
    return response.text


def fetch_nutrition(recipe_id):
    """Downloads one recipe's nutrition label and returns parse_nutrition's dict (or None)."""
    response = requests.get(RECIPE_URL, params={"recipe": recipe_id, "hide_allergens": 0},
                            headers=HEADERS, timeout=15)
    response.raise_for_status()
    return parse_nutrition(response.json())


def fetch_nutrition_with_retries(recipe_id, tries=3):
    """Tries a nutrition lookup up to `tries` times, waiting a bit longer after each miss,
    because the site sometimes refuses quick repeat requests. Returns None if every try fails."""
    for attempt in range(1, tries + 1):
        try:
            nutrition = fetch_nutrition(recipe_id)
        except Exception:  # network error, refused request or a reply that is not JSON
            nutrition = None
        if nutrition:
            return nutrition
        if attempt < tries:
            time.sleep(attempt)
    return None


def add_nutrition(menu, meal=None, on_update=None):
    """Fill nutrition for one meal or the full menu.

    Reuse identical recipe IDs across meal periods.
    Save completed lookups progressively when requested.
    """
    if menu.empty:
        return menu

    menu = menu.copy()
    menu["recipe_id"] = menu["recipe_id"].astype(str)
    menu["serving_size"] = menu["serving_size"].astype(object)

    for column in MACRO_COLUMNS:
        menu[column] = pd.to_numeric(
            menu[column], errors="coerce"
        )

    missing = menu[MACRO_COLUMNS].isna().any(axis=1)

    if meal is not None:
        missing &= (
            menu["meal_period"]
            .astype(str).str.strip().str.casefold()
            == str(meal).strip().casefold()
        )

    for recipe_id in menu.loc[missing, "recipe_id"].unique():
        same_recipe = menu["recipe_id"] == str(recipe_id)

        completed = menu.loc[
            same_recipe
            & menu[MACRO_COLUMNS].notna().all(axis=1)
        ]

        if not completed.empty:
            nutrition = completed.iloc[0][
                NUTRITION_COLUMNS
            ].to_dict()
        else:
            nutrition = fetch_nutrition_with_retries(
                recipe_id
            )
            time.sleep(0.2)

        if not nutrition:
            continue

        for column in NUTRITION_COLUMNS:
            value = nutrition.get(column)

            if value is None or pd.isna(value):
                continue

            empty_rows = same_recipe & menu[column].isna()
            menu.loc[empty_rows, column] = value

        if on_update is not None:
            on_update(menu)

    return menu


def cache_path(date_str, data_dir="data"):
    """Where the menu for a date is saved, like data/menu_2026-11-30.csv."""
    return os.path.join(data_dir, f"menu_{date_str}.csv")


def saved_today(path):
    """True if the file exists and was written today, so it is fresh enough to reuse."""
    if not os.path.exists(path):
        return False
    return datetime.fromtimestamp(os.path.getmtime(path)).date() == date.today()


def read_cached_menu(path):
    """Reads a saved menu CSV with ids as text and blank labels as empty text."""
    menu = pd.read_csv(path, dtype={"recipe_id": str})
    for label in ("dietary", "allergens"):
        menu[label] = menu[label].astype("string").fillna("")
    return menu


def _save_cached_menu(menu, path):
    """Atomically save menu data, including partial nutrition."""
    import tempfile

    directory = os.path.dirname(os.fspath(path)) or "."
    os.makedirs(directory, exist_ok=True)
    temp_path = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=directory,
            prefix=".menu_",
            suffix=".tmp",
            delete=False,
        ) as temp:
            temp_path = temp.name
            menu.to_csv(temp, index=False)

        os.replace(temp_path, path)

    finally:
        if temp_path and os.path.exists(temp_path):
            os.unlink(temp_path)


def get_menu(date_str, data_dir="data", meal=None):
    """Return the menu and nutrition for the requested meal.

    Preserve full-day listings and published hours.
    Save the menu before requesting nutrition.
    Without meal, retain the original full-day behavior.
    """
    path = cache_path(date_str, data_dir)

    if saved_today(path):
        menu = read_cached_menu(path)

    else:
        menu = parse_menu_html(
            fetch_menu_html(date_str)
        )

        if menu.empty:
            return menu

        _save_cached_menu(menu, path)

    missing = menu[MACRO_COLUMNS].isna().any(axis=1)

    if meal is not None:
        missing &= (
            menu["meal_period"]
            .astype(str).str.strip().str.casefold()
            == str(meal).strip().casefold()
        )

    if missing.any():
        menu = add_nutrition(
            menu,
            meal=meal,
            on_update=lambda data: _save_cached_menu(
                data, path
            ),
        )

        _save_cached_menu(menu, path)

    return menu
