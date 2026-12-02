"""Reads The Table at Leo's menu and nutrition facts from hoyaeats.com."""

import pandas as pd

MENU_COLUMNS = ["recipe_id", "name", "meal_period", "meal_hours", "station",
                "dietary", "allergens", "serving_size",
                "calories", "protein_g", "carbs_g", "fat_g"]


def get_menu(date_str):
    """Returns the menu for a date like '2026-11-30' as a DataFrame with MENU_COLUMNS.
    Cached in data/menu_<date>.csv and refetched daily.
    Returns an empty DataFrame with the same columns if no menu is posted."""
    pass
