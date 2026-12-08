
"""Today page routes for HungryHoyas."""

from datetime import datetime
from pathlib import Path
from datetime import datetime, timedelta

import pandas as pd

from flask import (
    current_app,
    Blueprint,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)


from app.db import get_user
from app.hoyaeats import get_menu
from app.meal_times import current_meal, EASTERN
from app.recommender import filter_menu, meal_target, recommend_plates

today_routes = Blueprint("today_routes", __name__)


@today_routes.route("/today", methods=["GET"])
def today():
    """Display the Today page using sample dining hall data."""

    username = session.get("username")

    if not username:
        return redirect(url_for("home_routes.home"))
    
    # Load this student's saved profile from SQLite.
    db_path = current_app.config.get(
        "DATABASE_PATH", "data/hungry_hoyas.db"
    )

    user = get_user(username, db_path=db_path)

    if user is None:
        session.clear()
        flash("Profile not found. Please sign in again.", "warning")
        return redirect(url_for("home_routes.home"))


    # Load today's real dining hall menu using Eastern time.
    date_str = datetime.now(EASTERN).strftime("%Y-%m-%d")
    menu = get_menu(date_str)
    meal_info = current_meal()

    lunch_items = filter_menu(
        menu_df=menu,
        meal=meal_info["meal"],
        diet=user["diet"],
        avoid=user["avoid"]
    )


    
    # Use the student's saved nutrition goals.
    goals = user["goals"]


    eaten = {
        "calories": 600,
        "protein_g": 30,
        "carbs_g": 50,
        "fat_g": 20
    }

    target = meal_target(
        goals,
        eaten,
        meals_left=max(1, meal_info["meals_left"])
    )

   
    # Check whether the student requested a dessert.
    include_treat = request.args.get("include_treat") == "1"
    session["demo_include_treat"] = include_treat


    # Only recommend plates when the dining hall is open.
    if meal_info["is_open"]:
        plates = recommend_plates(
            options_df=lunch_items,
            target=target,
            n=3,
            include_treat=include_treat
        )
    else:
        plates = []



    # Remember how many demo plates can be selected.
    session["demo_plate_count"] = len(plates)



    # Keep a snapshot of the current demo recommendations.
    # compact session-safe plate snapshots.
    session["demo_current_plates"] = [
        {
            "items": [
                {"name": str(item["name"])}
                for item in plate["items"]
            ],
            "totals": {
                macro: float(plate["totals"][macro])
                for macro in (
                    "calories", "protein_g", "carbs_g", "fat_g"
                )
            }
        }
        for plate in plates
    ]

    # Retrieve plates the student selected in this demo session.
    
    # Read saved plate snapshots instead of current recommendations.
    logged_plates = session.get("demo_logged_plates")

    # came from ChatGPT: migrate older index-only demo sessions.
    if logged_plates is None:
        previous_indices = session.get("logged_plate_indices", [])
        current_plates = session.get("demo_current_plates", [])

        logged_plates = [
            current_plates[index]
            for index in previous_indices
            if type(index) is int
            and 0 <= index < len(current_plates)
        ]

        session["demo_logged_plates"] = logged_plates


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
        sample_meal=meal_info["meal"],
        meal_is_open=meal_info["is_open"],
        sample_menu_count=len(lunch_items),
        sample_target=target,
        plates=plates,
        logged_plates=logged_plates,
        logged_totals=logged_totals,
        daily_goals=goals,
        include_treat=include_treat



    )



@today_routes.route("/log", methods=["POST"])
def log_plate():
    """Temporarily log a recommended plate in the demo session."""

    if not session.get("username"):
        return redirect(url_for("home_routes.home"))

    plate_index = request.form.get(
        "plate_index", type=int
    )


    current_plates = session.get("demo_current_plates", [])

    if (
        plate_index is None
        or plate_index < 0
        or plate_index >= len(current_plates)
    ):
        flash("Please select a valid plate.", "warning")
        return redirect(url_for("today_routes.today"))

   
    # Check the actual plate contents, not just the option number.
    selected_plate = current_plates[plate_index]
    saved_plates = session.get("demo_logged_plates", [])

    already_logged = any(
        saved["items"] == selected_plate["items"]
        and saved["totals"] == selected_plate["totals"]
        for saved in saved_plates
    )

    if already_logged:
        flash("You've already logged this plate.", "warning")

    else:
        saved_plates.append(selected_plate)
        session["demo_logged_plates"] = saved_plates

        # Keep the older index list for compatibility.
        logged = session.get("logged_plate_indices", [])
        logged.append(plate_index)
        session["logged_plate_indices"] = logged

        flash("Plate added to your demo meal log!", "success")
    

    return redirect(
        url_for(
            "today_routes.today",
            include_treat=1 if session.get("demo_include_treat") else 0
        )
    )

