import pytest

from app.macros import bmr, calculate_goals


def test_bmr_female():
    assert bmr(20, "female", 65, 140) == pytest.approx(1405.9, abs=0.1)


def test_bmr_male():
    assert bmr(20, "male", 70, 170) == pytest.approx(1787.4, abs=0.1)


def test_calculate_goals_maintain():
    goals = calculate_goals(20, "female", 65, 140, "moderate", "maintain")
    assert goals == {"calories": 2179, "protein_g": 112, "carbs_g": 296, "fat_g": 61}


def test_cut_and_bulk_change_calories():
    maintain = calculate_goals(20, "male", 70, 170, "light", "maintain")
    cut = calculate_goals(20, "male", 70, 170, "light", "cut")
    bulk = calculate_goals(20, "male", 70, 170, "light", "bulk")
    assert cut["calories"] == maintain["calories"] - 500
    assert bulk["calories"] == maintain["calories"] + 300


def test_more_activity_means_more_calories():
    sedentary = calculate_goals(20, "female", 65, 140, "sedentary", "maintain")
    very = calculate_goals(20, "female", 65, 140, "very", "maintain")
    assert very["calories"] > sedentary["calories"]


def test_macros_add_up_to_calories():
    goals = calculate_goals(20, "male", 70, 170, "very", "bulk")
    macro_calories = goals["protein_g"] * 4 + goals["carbs_g"] * 4 + goals["fat_g"] * 9
    assert macro_calories == pytest.approx(goals["calories"], abs=10)