
"""Today page routes for HungryHoyas."""

from pathlib import Path

import pandas as pd

from flask import (
    Blueprint,
    flash,
    redirect,
    render_template,
    request,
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


    # Remember how many demo plates can be selected.
    session["demo_plate_count"] = len(plates)

    # Retrieve plates the student selected in this demo session.
    logged_indices = session.get("logged_plate_indices", [])

    logged_plates = [
        plates[index]
        for index in logged_indices
        if type(index) is int and 0 <= index < len(plates)
    ]


    # Calculate nutrition totals from logged demo plates.
    macros = ["calories", "protein_g", "carbs_g", "fat_g"]

    logged_totals = {
        macro: sum(
            plate["totals"][macro] for plate in logged_plates
        )
        for macro in macros
    }


    return render_template(
        "today.html",
        username=username,
        sample_meal="Lunch",
        sample_menu_count=len(lunch_items),
        sample_target=target,
        plates=plates,
        logged_plates=logged_plates,
        logged_totals=logged_totals,
        daily_goals=goals


    )



@today_routes.route("/log", methods=["POST"])
def log_plate():
    """Temporarily log a recommended plate in the demo session."""

    if not session.get("username"):
        return redirect(url_for("home_routes.home"))

    plate_index = request.form.get(
        "plate_index", type=int
    )

    plate_count = session.get("demo_plate_count", 0)

    if (
        plate_index is None
        or plate_index < 0
        or plate_index >= plate_count
    ):
        flash("Please select a valid plate.", "warning")
        return redirect(url_for("today_routes.today"))

    logged = session.get("logged_plate_indices", [])

    if plate_index in logged:
        flash("You've already logged this plate.", "warning")
    else:
        logged.append(plate_index)
        session["logged_plate_indices"] = logged

        flash("Plate added to your demo meal log!", "success")

    return redirect(url_for("today_routes.today"))

