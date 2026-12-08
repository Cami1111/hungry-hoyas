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


def add_nutrition(menu):
    """Fills in serving size and macros for every row that is still missing them.
    Each recipe is looked up once, even if it is served at several meals."""
    missing_ids = menu.loc[menu["calories"].isna(), "recipe_id"].unique()
    nutrition_rows = []
    for recipe_id in missing_ids:
        nutrition = fetch_nutrition_with_retries(recipe_id)
        if nutrition:
            nutrition["recipe_id"] = recipe_id
            nutrition_rows.append(nutrition)
        time.sleep(0.5)  # be polite to the server

    if not nutrition_rows:
        return menu

    found = pd.DataFrame(nutrition_rows).set_index("recipe_id")
    menu = menu.copy()
    for column in NUTRITION_COLUMNS:
        looked_up = menu["recipe_id"].map(found[column])
        menu[column] = menu[column].astype(object).where(menu[column].notna(), looked_up)
    menu[MACRO_COLUMNS] = menu[MACRO_COLUMNS].astype(float)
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
    menu[["dietary", "allergens"]] = menu[["dietary", "allergens"]].fillna("")
    return menu


def get_menu(date_str, data_dir="data"):
    """Returns the menu for a date like '2026-11-30' as a DataFrame with MENU_COLUMNS.
    Cached in data/menu_<date>.csv and refetched daily. Items whose nutrition lookup
    failed are looked up again on the next call, and the cache is updated.
    Returns an empty DataFrame with the same columns if no menu is posted."""
    path = cache_path(date_str, data_dir)
    if saved_today(path):
        menu = read_cached_menu(path)
    else:
        menu = parse_menu_html(fetch_menu_html(date_str))
        if menu.empty:
            return menu

    if menu["calories"].isna().any():
        menu = add_nutrition(menu)
        menu.to_csv(path, index=False)
    return menu