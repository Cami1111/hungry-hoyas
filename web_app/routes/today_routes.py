
"""Today page routes for HungryHoyas."""

from pathlib import Path

import pandas as pd
from flask import (
    Blueprint,
    redirect,
    render_template,
    session,
    url_for,
)


from app.recommender import filter_menu, meal_target, recommend_plates

today_routes = Blueprint("today_routes", __name__)


@today_routes.route("/today", methods=["GET"])
def today():
    """Display the Today page using sample dining hall data."""

    username = session.get("username")

    if not username:
        return redirect(url_for("home_routes.home"))

    # Temporary sample menu until Camille's live scraper is ready.
    sample_path = (
        Path(__file__).resolve().parents[2]
        / "tests"
        / "fixtures"
        / "menu_2026-11-30.csv"
    )

    menu = pd.read_csv(
        sample_path,
        dtype={"recipe_id": str}
    )

    lunch_items = filter_menu(
        menu_df=menu,
        meal="Lunch",
        diet="",
        avoid=[]
    )

    # Temporary example values until profile saving is connected.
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

    target = meal_target(goals, eaten, meals_left=2)


    # Generate recommendations from the saved sample menu.
    plates = recommend_plates(
        options_df=lunch_items,
        target=target,
        n=3
    )


   
    return render_template(
        "today.html",
        username=username,
        sample_meal="Lunch",
        sample_menu_count=len(lunch_items),
        sample_target=target,
        plates=plates
    )
