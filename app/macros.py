"""Works out daily calorie and macro goals from a student's body and activity."""

ACTIVITY_MULTIPLIERS = {"sedentary": 1.2, "light": 1.375, "moderate": 1.55, "very": 1.725}
GOAL_ADJUSTMENTS = {"cut": -500, "maintain": 0, "bulk": 300}
PROTEIN_G_PER_LB = 0.8
FAT_SHARE = 0.25


def bmr(age, sex, height_in, weight_lb):
    """Calories burned at rest (Mifflin-St Jeor), using inches and pounds."""
    weight_kg = weight_lb * 0.453592
    height_cm = height_in * 2.54
    base = 10 * weight_kg + 6.25 * height_cm - 5 * age
    if sex == "male":
        return base + 5
    return base - 161


def calculate_goals(age, sex, height_in, weight_lb, activity, goal):
    """Daily goals as {"calories", "protein_g", "carbs_g", "fat_g"}.
    activity: sedentary | light | moderate | very; goal: cut | maintain | bulk."""
    calories = bmr(age, sex, height_in, weight_lb) * ACTIVITY_MULTIPLIERS[activity]
    calories = round(calories + GOAL_ADJUSTMENTS[goal])

    protein_g = round(weight_lb * PROTEIN_G_PER_LB)
    fat_g = round(calories * FAT_SHARE / 9)
    carbs_g = round((calories - protein_g * 4 - fat_g * 9) / 4)

    return {"calories": calories, "protein_g": protein_g, "carbs_g": carbs_g, "fat_g": fat_g}