
"""Tests for the HungryHoyas recommendation functions."""


import pandas as pd

from app.recommender import (
    classify_food_group,
    filter_menu,
    meal_target,
    plate_status,
)


def test_meal_target():
    """Check that remaining nutrition is split across meals."""

    goals = {
        "calories": 2200,
        "protein_g": 150,
        "carbs_g": 250,
        "fat_g": 70
    }

    eaten = {
        "calories": 600,
        "protein_g": 30,
        "carbs_g": 50,
        "fat_g": 20
    }

    result = meal_target(goals, eaten, 2)

    assert result["calories"] == 800
    assert result["protein_g"] == 60
    assert result["carbs_g"] == 100
    assert result["fat_g"] == 25



def test_filter_menu():
    """Check that menu filtering removes unsuitable foods."""

    menu = pd.read_csv(
        "tests/fixtures/menu_2026-11-30.csv",
        dtype={"recipe_id": str}
    )

    result = filter_menu(
        menu_df=menu,
        meal="Lunch",
        diet="",
        avoid=["milk"]
    )

    assert not result.empty

    assert (result["meal_period"] == "Lunch").all()

    assert (
        ~result["station"].str.strip().str.lower().isin(
            ["beverages", "salad dressings"]
        )
    ).all()

    for allergens in result["allergens"]:
        labels = [
            label.strip().lower()
            for label in str(allergens).split(",")
        ]
        assert "milk" not in labels

    assert result["recipe_id"].is_unique




def test_filter_menu_diet_and_allergens():
    """Check vegan, allergen, and pork restrictions."""

    menu = pd.DataFrame({
        "recipe_id": ["1", "2", "3", "4", "5"],
        "meal_period": ["Lunch"] * 5,
        "station": ["Grill"] * 5,
        "dietary": [
            "vegan, vegetarian",
            "vegan",
            "vegan",
            "pork",
            "vegetarian"
        ],
        "allergens": ["", "soy", "gluten", "", ""],
        "calories": [120, 180, 210, 300, 150],
        "protein_g": [3, 10, 5, 19, 3],
        "carbs_g": [25, 8, 36, 4, 20],
        "fat_g": [1, 12, 4, 20, 4]
    })

    vegan_result = filter_menu(
        menu, "Lunch", "vegan", ["soy", "gluten", "pork"]
    )

    assert vegan_result["recipe_id"].tolist() == ["1"]

    no_pork_result = filter_menu(
        menu, "Lunch", "", ["pork"]
    )

    assert "4" not in no_pork_result["recipe_id"].tolist()




def test_classify_food_group():
    """Check that foods are assigned to the correct groups."""

    cream_cheese = {
        "name": "Vegetable Cream Cheese",
        "calories": 100,
        "protein_g": 2,
        "carbs_g": 3
    }

    pepperoni = {
        "name": "Pepperoni Pizza",
        "calories": 300,
        "protein_g": 12,
        "carbs_g": 35
    }

    broccoli = {
        "name": "Garlic Broccoli",
        "calories": 60,
        "protein_g": 2,
        "carbs_g": 10
    }

    chicken = {
        "name": "Grilled Seasoned Chicken Breast",
        "calories": 165,
        "protein_g": 31,
        "carbs_g": 0
    }

    assert classify_food_group(cream_cheese) == "other"
    assert classify_food_group(pepperoni) != "veggie"
    assert classify_food_group(broccoli) == "veggie"
    assert classify_food_group(chicken) == "protein"




def test_plate_status():
    """Check the three plate status categories."""

    target = {
        "calories": 1000,
        "protein_g": 100,
        "carbs_g": 100,
        "fat_g": 50
    }

    cases = [
        (0.05, "On track", "success"),
        (0.15, "Slightly off track", "warning"),
        (0.30, "Off track", "danger")
    ]

    for difference, label, color in cases:
        totals = {
            macro: value * (1 + difference)
            for macro, value in target.items()
        }

        result = plate_status(totals, target)

        assert result["label"] == label
        assert result["color"] == color
