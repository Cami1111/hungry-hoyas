
"""Meal recommendation functions for HungryHoyas."""
import re 
from itertools import combinations
import pandas as pd

def meal_target(goals, eaten, meals_left):
    """Calculate the nutrition target for each remaining meal."""

    if meals_left <= 0:
        raise ValueError("Meals remaining must be greater than zero.")

    target = {}

    for macro in ["calories", "protein_g", "carbs_g", "fat_g"]:
        remaining = goals[macro] - eaten[macro]
        target[macro] = round(remaining / meals_left)

    return target



#  pandas filtering and exact dietary label matching.
def filter_menu(menu_df, meal, diet, avoid):
    """Filter menu items by meal, diet, and avoided foods."""

    macro_columns = [
        "calories", "protein_g", "carbs_g", "fat_g"
    ]

    valid_rows = []
    seen_ids = set()

    avoid_labels = {
        label.strip().lower() for label in (avoid or [])
    }

    for index, food in menu_df.iterrows():

        if food["meal_period"] != meal:
            continue

        station = str(food["station"]).strip().lower()
        if station in ["beverages", "salad dressings"]:
            continue

        if any(pd.isna(food[col]) for col in macro_columns):
            continue

        if food["calories"] <= 0:
            continue

        dietary_labels = {
            label.strip().lower()
            for label in str(food["dietary"]).split(",")
        }

        allergen_labels = {
            label.strip().lower()
            for label in str(food["allergens"]).split(",")
        }

        if diet and diet.strip().lower() not in dietary_labels:
            continue

        if avoid_labels.intersection(
            dietary_labels.union(allergen_labels)
        ):
            continue

        recipe_id = str(food["recipe_id"])

        if recipe_id in seen_ids:
            continue

        seen_ids.add(recipe_id)
        valid_rows.append(index)

    return menu_df.loc[valid_rows].copy()




#regex for whole-word food matching.
def classify_food_group(row):
    """Classify a menu item as protein, veggie, fruit, carb, or other."""

    name = str(row["name"]).lower()
    calories = float(row["calories"])
    protein = float(row["protein_g"])
    carbs = float(row["carbs_g"])

    condiments = [
        "cream cheese", "hummus", "sauce", "butter",
        "dressing", "spread", "dip", "tzatziki",
        "jam", "jelly", "syrup", "gravy", "mayo",
        "aioli", "salsa", "guacamole", "oil", "vinaigrette"
    ]

    vegetables = [
        "broccoli", "spinach", "salad", "greens",
        "carrot", "pepper", "tomato", "zucchini",
        "kale", "vegetable", "cucumber", "mushroom",
        "cauliflower", "asparagus", "squash",
        "brussels", "green bean", "corn", "onion",
        "lettuce", "romaine", "beet", "celery",
        "cabbage", "eggplant", "pea"
    ]

    fruits = [
        "apple", "banana", "orange", "melon",
        "berry", "grape", "pineapple", "fruit",
        "mandarin", "pear", "peach"
    ]

    if any(
        re.search(r"\b" + re.escape(word) + r"\b", name)
        for word in condiments
    ):
        return "other"

    if pd.isna(calories) or calories <= 0:
        return "other"

    if protein * 4 / calories >= 0.30:
        return "protein"

    # Fruit salads should not count as vegetables.
    if "fruit salad" in name:
        return "fruit"

    if any(
        re.search(r"\b" + re.escape(word) + r"\b", name)
        for word in vegetables
    ):
        return "veggie"

    if any(
        re.search(r"\b" + re.escape(word) + r"\b", name)
        for word in fruits
    ):
        return "fruit"

    if carbs * 4 / calories >= 0.50:
        return "carb"

    return "other"




def plate_status(totals, target):
    """Evaluate how closely a plate matches nutrition targets."""

    differences = []

    for macro in ["calories", "protein_g", "carbs_g", "fat_g"]:
        goal = target[macro]

        if goal <= 0:
            raise ValueError("Plate targets must be positive.")

        difference = abs(totals[macro] - goal) / goal
        differences.append(difference)

    average_difference = sum(differences) / len(differences)

    if average_difference <= 0.10:
        return {"label": "On track", "color": "success"}

    if average_difference <= 0.20:
        return {"label": "Slightly off track", "color": "warning"}

    return {"label": "Off track", "color": "danger"}


# generate and rank balanced food combinations.

def recommend_plates(options_df, target, n=3, include_treat=False):
    """Return up to n balanced plates, optionally with one sweet treat."""

    macros = ["calories", "protein_g", "carbs_g", "fat_g"]

    weights = {
        "calories": 1.5,
        "protein_g": 2.0,
        "carbs_g": 1.0,
        "fat_g": 1.0
    }

    if n <= 0 or any(target[macro] <= 0 for macro in macros):
        return []

    proteins = []
    sides = []
    treats = []

    for row in options_df.to_dict("records"):

        if any(pd.isna(row[macro]) for macro in macros):
            continue

        if row["calories"] <= 0:
            continue

        food = dict(row)
        station = str(food["station"]).strip().lower()

        if station == "sweets":
            food["food_group"] = "other"
            treats.append(food)
            continue

        if food["calories"] < 40:
            continue

        food["food_group"] = classify_food_group(food)

        if food["food_group"] == "protein":
            proteins.append(food)

        elif food["food_group"] in ("veggie", "fruit", "carb"):
            sides.append(food)

    if include_treat and not treats:
        return []

    selected = []

    side_counts = [1, 2] if include_treat else [2, 3]
    treat_options = treats if include_treat else [None]

    for _ in range(n):
        best = None

        for protein in proteins:
            for side_count in side_counts:
                for side_combo in combinations(sides, side_count):

                    carb_count = sum(
                        food["food_group"] == "carb"
                        for food in side_combo
                    )

                    if carb_count > 1:
                        continue

                    has_vegetable = any(
                        food["food_group"] == "veggie"
                        and "tbsp" not in str(
                            food["serving_size"]
                        ).lower()
                        for food in side_combo
                    )

                    if not has_vegetable:
                        continue

                    for treat in treat_options:

                        plate = (protein,) + side_combo

                        if treat is not None:
                            plate += (treat,)

                        item_ids = {
                            str(food["recipe_id"])
                            for food in plate
                        }

                        if len(item_ids) != len(plate):
                            continue

                        too_similar = any(
                            len(item_ids & {
                                str(food["recipe_id"])
                                for food in previous["items"]
                            }) >= 2
                            for previous in selected
                        )

                        if too_similar:
                            continue

                        totals = {
                            macro: sum(
                                food[macro] for food in plate
                            )
                            for macro in macros
                        }

                        score = sum(
                            weights[macro]
                            * abs(totals[macro] - target[macro])
                            / target[macro]
                            for macro in macros
                        )

                        if best is None or score < best["score"]:
                            best = {
                                "items": list(plate),
                                "totals": totals,
                                "score": score,
                                "status": plate_status(totals, target)
                            }

        if best is None:
            break

        selected.append(best)

    return selected





def find_swap(item, options_df, exclude_names):
    """Find the closest alternative in the same food group."""

    macros = ["calories", "protein_g", "carbs_g", "fat_g"]

    food_group = item.get("food_group") or classify_food_group(item)

    excluded = {
        str(name).strip().lower()
        for name in (exclude_names or [])
    }

    excluded.add(str(item["name"]).strip().lower())

    best_item = None
    best_score = float("inf")

    for candidate in options_df.to_dict("records"):

        name = str(candidate["name"]).strip().lower()

        if name in excluded:
            continue

        if any(pd.isna(candidate[macro]) for macro in macros):
            continue

        if classify_food_group(candidate) != food_group:
            continue

        score = sum(
            abs(candidate[macro] - item[macro])
            / max(abs(item[macro]), 1)
            for macro in macros
        )

        if score < best_score:
            best_score = score
            best_item = dict(candidate)
            best_item["food_group"] = food_group

    return best_item
