"""Reads The Table at Leo's menu and nutrition facts from hoyaeats.com."""

import pandas as pd
from bs4 import BeautifulSoup

MENU_COLUMNS = ["recipe_id", "name", "meal_period", "meal_hours", "station",
                "dietary", "allergens", "serving_size",
                "calories", "protein_g", "carbs_g", "fat_g"]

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

def get_menu(date_str):
    """Returns the menu for a date like '2026-11-30' as a DataFrame with MENU_COLUMNS.
    Cached in data/menu_<date>.csv and refetched daily.
    Returns an empty DataFrame with the same columns if no menu is posted."""
    pass
