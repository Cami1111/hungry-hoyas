
"""Tests for the HungryHoyas recommendation functions."""

import pandas as pd

from app.recommender import (
    classify_food_group,
    filter_menu,
    find_swap,
    meal_target,
    plate_status,
    recommend_plates,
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


def test_recommend_plates():
    """Check that recommended plates are balanced."""

    menu = pd.DataFrame([
        {
            "recipe_id": "101",
            "name": "Grilled Chicken Breast",
            "station": "Grill",
            "serving_size": "4 oz",
            "calories": 180,
            "protein_g": 35,
            "carbs_g": 0,
            "fat_g": 4
        },
        {
            "recipe_id": "102",
            "name": "Roasted Turkey",
            "station": "Comfort",
            "serving_size": "4 oz",
            "calories": 170,
            "protein_g": 30,
            "carbs_g": 0,
            "fat_g": 5
        },
        {
            "recipe_id": "103",
            "name": "Garlic Broccoli",
            "station": "Veggies",
            "serving_size": "1 cup",
            "calories": 60,
            "protein_g": 2,
            "carbs_g": 10,
            "fat_g": 1
        },
        {
            "recipe_id": "104",
            "name": "Steamed Spinach",
            "station": "Veggies",
            "serving_size": "1 cup",
            "calories": 50,
            "protein_g": 3,
            "carbs_g": 7,
            "fat_g": 1
        },
        {
            "recipe_id": "105",
            "name": "Brown Rice",
            "station": "Sides",
            "serving_size": "1 cup",
            "calories": 200,
            "protein_g": 4,
            "carbs_g": 45,
            "fat_g": 2
        },
        {
            "recipe_id": "106",
            "name": "Fresh Apple",
            "station": "Fruit",
            "serving_size": "1 each",
            "calories": 95,
            "protein_g": 0,
            "carbs_g": 25,
            "fat_g": 0
        }
    ])

    target = {
        "calories": 600,
        "protein_g": 50,
        "carbs_g": 70,
        "fat_g": 20
    }

    plates = recommend_plates(menu, target, n=3)

    assert 1 <= len(plates) <= 3

    for plate in plates:
        items = plate["items"]
        groups = [item["food_group"] for item in items]

        assert 3 <= len(items) <= 4
        assert groups.count("protein") == 1
        assert groups.count("carb") <= 1
        assert "veggie" in groups

        assert "totals" in plate
        assert "score" in plate
        assert "status" in plate


def test_find_swap():
    """Check that food swaps use the same food group."""

    original = {
        "name": "Grilled Chicken Breast",
        "food_group": "protein",
        "calories": 180,
        "protein_g": 35,
        "carbs_g": 0,
        "fat_g": 4
    }

    alternatives = pd.DataFrame([
        {
            "name": "Roasted Turkey",
            "calories": 170,
            "protein_g": 30,
            "carbs_g": 0,
            "fat_g": 5
        },
        {
            "name": "Grilled Salmon",
            "calories": 220,
            "protein_g": 35,
            "carbs_g": 0,
            "fat_g": 12
        },
        {
            "name": "Steamed Broccoli",
            "calories": 60,
            "protein_g": 2,
            "carbs_g": 10,
            "fat_g": 1
        }
    ])

    swap = find_swap(original, alternatives, [])

    assert swap is not None
    assert swap["name"] == "Roasted Turkey"
    assert swap["food_group"] == "protein"

    swap_without_turkey = find_swap(
        original, alternatives, ["Roasted Turkey"]
    )

    assert swap_without_turkey["name"] == "Grilled Salmon"

    no_swap = find_swap(
        original,
        alternatives,
        ["Roasted Turkey", "Grilled Salmon"]
    )

    assert no_swap is None


def test_recommend_plates_with_treat():
    """Check that sweet treats are included in plate recommendations."""

    menu = pd.DataFrame([
        {
            "recipe_id": "201",
            "name": "Grilled Chicken Breast",
            "station": "Grill",
            "serving_size": "4 oz",
            "calories": 180,
            "protein_g": 35,
            "carbs_g": 0,
            "fat_g": 4
        },
        {
            "recipe_id": "202",
            "name": "Steamed Broccoli",
            "station": "Vegetables",
            "serving_size": "1 cup",
            "calories": 60,
            "protein_g": 2,
            "carbs_g": 10,
            "fat_g": 1
        },
        {
            "recipe_id": "203",
            "name": "Brown Rice",
            "station": "Sides",
            "serving_size": "1 cup",
            "calories": 200,
            "protein_g": 4,
            "carbs_g": 45,
            "fat_g": 2
        },
        {
            "recipe_id": "204",
            "name": "Chocolate Cookie",
            "station": "Sweets",
            "serving_size": "1 each",
            "calories": 180,
            "protein_g": 3,
            "carbs_g": 26,
            "fat_g": 8
        }
    ])

    target = {
        "calories": 600,
        "protein_g": 50,
        "carbs_g": 80,
        "fat_g": 20
    }

    plates = recommend_plates(
        menu, target, n=3, include_treat=True
    )

    assert len(plates) >= 1

    for plate in plates:
        items = plate["items"]

        assert 3 <= len(items) <= 4

        sweets = [
            item for item in items
            if item["station"].lower() == "sweets"
        ]

        assert len(sweets) == 1

        for macro in [
            "calories", "protein_g", "carbs_g", "fat_g"
        ]:
            assert plate["totals"][macro] == sum(
                item[macro] for item in items
            )

    plain_plates = recommend_plates(
        menu, target, n=3, include_treat=False
    )

    assert len(plain_plates) >= 1

    for plate in plain_plates:
        assert all(
            item["station"].lower() != "sweets"
            for item in plate["items"]
        )


def test_fruit_salad_not_used_as_vegetable_swap():
    """Check fruit salad cannot replace a vegetable."""

    original = {
        "name": "Greek Salad",
        "food_group": "veggie",
        "calories": 210,
        "protein_g": 5,
        "carbs_g": 15,
        "fat_g": 10
    }

    alternatives = pd.DataFrame([
        {
            "name": "Fresh Fruit Salad",
            "calories": 35,
            "protein_g": 0,
            "carbs_g": 8,
            "fat_g": 0
        },
        {
            "name": "Steamed Broccoli",
            "calories": 45,
            "protein_g": 3,
            "carbs_g": 5,
            "fat_g": 0
        }
    ])

    assert classify_food_group(
        alternatives.iloc[0]
    ) == "fruit"

    replacement = find_swap(
        original,
        alternatives,
        []
    )

    assert replacement is not None
    assert replacement["name"] == "Steamed Broccoli"


# Regression tests for Camille's swap concerns.

def test_treat_swap_stays_in_sweets_and_avoids_sauce():
    """Dessert must swap for dessert, not a sauce."""

    original = {
        "recipe_id": "301",
        "name": "Chocolate Cookie",
        "station": "Sweets",
        "serving_size": "1 each",
        "food_group": "other",
        "calories": 180,
        "protein_g": 3,
        "carbs_g": 26,
        "fat_g": 8
    }

    alternatives = pd.DataFrame([
        {
            "recipe_id": "302",
            "name": "Chocolate Sauce",
            "station": "Sweets",
            "serving_size": "1 cup",
            "calories": 179,
            "protein_g": 3,
            "carbs_g": 26,
            "fat_g": 8
        },
        {
            "recipe_id": "303",
            "name": "Vanilla Cookie",
            "station": "Sweets",
            "serving_size": "1 each",
            "calories": 190,
            "protein_g": 4,
            "carbs_g": 28,
            "fat_g": 8
        }
    ])

    replacement = find_swap(original, alternatives, [])

    assert replacement is not None
    assert replacement["name"] == "Vanilla Cookie"
    assert replacement["station"] == "Sweets"
    assert replacement["food_group"] == "other"


def test_treat_swap_returns_none_without_valid_dessert():
    """Never substitute a non-dessert when no treat is eligible."""

    original = {
        "name": "Chocolate Cookie",
        "station": "Sweets",
        "food_group": "other",
        "calories": 180,
        "protein_g": 3,
        "carbs_g": 26,
        "fat_g": 8
    }

    alternatives = pd.DataFrame([
        {
            "name": "Chocolate Sauce",
            "station": "Condiments",
            "serving_size": "1 cup",
            "calories": 170,
            "protein_g": 3,
            "carbs_g": 25,
            "fat_g": 8
        }
    ])

    assert find_swap(original, alternatives, []) is None


def test_regular_swap_rejects_small_and_low_calorie_items():
    """Reject items below 40 calories or measured in tablespoons."""

    original = {
        "name": "Garlic Broccoli",
        "station": "Vegetables",
        "serving_size": "1 cup",
        "food_group": "veggie",
        "calories": 60,
        "protein_g": 2,
        "carbs_g": 10,
        "fat_g": 1
    }

    alternatives = pd.DataFrame([
        {
            "name": "Steamed Spinach",
            "station": "Vegetables",
            "serving_size": "1 cup",
            "calories": 35,
            "protein_g": 2,
            "carbs_g": 5,
            "fat_g": 1
        },
        {
            "name": "Sauteed Kale",
            "station": "Vegetables",
            "serving_size": "2 Tbsp",
            "calories": 62,
            "protein_g": 2,
            "carbs_g": 10,
            "fat_g": 1
        },
        {
            "name": "Roasted Zucchini",
            "station": "Vegetables",
            "serving_size": "1 cup",
            "calories": 80,
            "protein_g": 2,
            "carbs_g": 10,
            "fat_g": 1
        }
    ])

    replacement = find_swap(original, alternatives, [])

    assert replacement is not None
    assert replacement["name"] == "Roasted Zucchini"
    assert replacement["food_group"] == "veggie"


def test_regular_food_cannot_swap_into_sweets():
    """A normal side cannot become a dessert during a swap."""

    original = {
        "name": "Fresh Apple",
        "station": "Fruit",
        "serving_size": "1 each",
        "food_group": "fruit",
        "calories": 95,
        "protein_g": 0,
        "carbs_g": 25,
        "fat_g": 0
    }

    alternatives = pd.DataFrame([
        {
            "name": "Apple Tart",
            "station": "Sweets",
            "serving_size": "1 each",
            "calories": 96,
            "protein_g": 0,
            "carbs_g": 25,
            "fat_g": 0
        },
        {
            "name": "Fresh Pear",
            "station": "Fruit",
            "serving_size": "1 each",
            "calories": 110,
            "protein_g": 0,
            "carbs_g": 28,
            "fat_g": 0
        }
    ])

    replacement = find_swap(original, alternatives, [])

    assert replacement is not None
    assert replacement["name"] == "Fresh Pear"
    assert replacement["food_group"] == "fruit"


def test_breakfast_uses_fruit_instead_of_vegetable():
    """Breakfast can form a plate without vegetables."""
    menu = pd.DataFrame([
        {
            "recipe_id": "b101",
            "name": "Nonfat Greek Yogurt",
            "station": "Breakfast",
            "serving_size": "1 cup",
            "calories": 130,
            "protein_g": 18,
            "carbs_g": 8,
            "fat_g": 2,
        },
        {
            "recipe_id": "b102",
            "name": "Fresh Apple",
            "station": "Fruit",
            "serving_size": "1 each",
            "calories": 95,
            "protein_g": 0,
            "carbs_g": 25,
            "fat_g": 0,
        },
        {
            "recipe_id": "b103",
            "name": "Plain Bagel",
            "station": "Breakfast",
            "serving_size": "1 each",
            "calories": 250,
            "protein_g": 9,
            "carbs_g": 50,
            "fat_g": 2,
        },
    ])

    target = {
        "calories": 650,
        "protein_g": 37,
        "carbs_g": 85,
        "fat_g": 18,
    }

    breakfast = recommend_plates(
        menu, target, n=1, meal="Breakfast"
    )

    assert len(breakfast) == 1

    groups = [
        food["food_group"]
        for food in breakfast[0]["items"]
    ]

    assert groups.count("protein") == 1
    assert "fruit" in groups
    assert groups.count("carb") <= 1

    # The normal vegetable requirement remains intact.
    lunch = recommend_plates(
        menu, target, n=1, meal="Lunch"
    )

    assert lunch == []


def test_prelunch_recommends_protein_and_one_side():
    """Pre-lunch can form picks without vegetables or fruit."""
    menu = pd.DataFrame([
        {
            "recipe_id": "p1",
            "name": "Scrambled Eggs",
            "station": "Comfort",
            "serving_size": "0.5 cup",
            "calories": 200,
            "protein_g": 17,
            "carbs_g": 0,
            "fat_g": 13,
        },
        {
            "recipe_id": "p2",
            "name": "Turkey Sausage Patty",
            "station": "Comfort",
            "serving_size": "1 each",
            "calories": 90,
            "protein_g": 7,
            "carbs_g": 0,
            "fat_g": 6,
        },
        {
            "recipe_id": "p3",
            "name": "Hash Brown Potatoes",
            "station": "Comfort",
            "serving_size": "0.5 cup",
            "calories": 130,
            "protein_g": 2,
            "carbs_g": 21,
            "fat_g": 4.5,
        },
        {
            "recipe_id": "p4",
            "name": "Plain Bagel",
            "station": "Waffles/Bagel",
            "serving_size": "1 each",
            "calories": 260,
            "protein_g": 9,
            "carbs_g": 54,
            "fat_g": 1.5,
        },
    ])

    target = {
        "calories": 600,
        "protein_g": 35,
        "carbs_g": 70,
        "fat_g": 20,
    }

    picks = recommend_plates(
        menu,
        target,
        n=3,
        meal="Pre-lunch",
    )

    assert 1 <= len(picks) <= 3

    for pick in picks:
        assert len(pick["items"]) == 2

        groups = [
            food["food_group"]
            for food in pick["items"]
        ]

        assert groups.count("protein") == 1
        assert groups.count("carb") <= 1
        assert pick["status"]["label"] == "Pre-lunch pick"

    # Requesting an unavailable treat should not
    # remove the ordinary Pre-lunch recommendations.
    with_treat = recommend_plates(
        menu,
        target,
        n=3,
        meal="Pre-lunch",
        include_treat=True,
    )

    assert len(with_treat) >= 1



def test_prelunch_prefers_fruit_when_available():
    """Use an eligible fruit as the third Pre-lunch item."""

    menu = pd.DataFrame([
        {
            "recipe_id": "p1",
            "name": "Scrambled Eggs",
            "station": "Comfort",
            "serving_size": "1 cup",
            "calories": 200,
            "protein_g": 20,
            "carbs_g": 4,
            "fat_g": 12,
        },
        {
            "recipe_id": "p2",
            "name": "Hash Brown Potatoes",
            "station": "Comfort",
            "serving_size": "1 cup",
            "calories": 160,
            "protein_g": 2,
            "carbs_g": 30,
            "fat_g": 3,
        },
        {
            "recipe_id": "p3",
            "name": "Pineapple Chunks",
            "station": "Fruit",
            "serving_size": "1 cup",
            "calories": 80,
            "protein_g": 0,
            "carbs_g": 20,
            "fat_g": 0,
        },
    ])

    goal = {
        "calories": 600,
        "protein_g": 35,
        "carbs_g": 80,
        "fat_g": 20,
    }

    picks = recommend_plates(
        menu, goal, meal="Pre-lunch"
    )

    assert picks
    assert all(len(p["items"]) == 3 for p in picks)

    assert all(
        any(
            food["name"] == "Pineapple Chunks"
            for food in pick["items"]
        )
        for pick in picks
    )


def test_prelunch_without_fruit_still_has_picks():
    """Keep two-item picks if no eligible fruit exists."""

    menu = pd.DataFrame([
        {
            "recipe_id": "p1",
            "name": "Scrambled Eggs",
            "station": "Comfort",
            "serving_size": "1 cup",
            "calories": 200,
            "protein_g": 20,
            "carbs_g": 4,
            "fat_g": 12,
        },
        {
            "recipe_id": "p2",
            "name": "Hash Brown Potatoes",
            "station": "Comfort",
            "serving_size": "1 cup",
            "calories": 160,
            "protein_g": 2,
            "carbs_g": 30,
            "fat_g": 3,
        },
    ])

    goal = {
        "calories": 600,
        "protein_g": 35,
        "carbs_g": 80,
        "fat_g": 20,
    }

    picks = recommend_plates(
        menu, goal, meal="Pre-lunch"
    )

    assert picks
    assert all(len(p["items"]) == 2 for p in picks)
