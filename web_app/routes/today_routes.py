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


from app.db import get_user, get_meals, log_meal
from app.hoyaeats import MENU_COLUMNS, get_menu
from web_app.menu_schedule import published_meal_status
from app.meal_times import current_meal, EASTERN
from app.recommender import (
    filter_menu,
    meal_target,
    recommend_plates,
    find_swap,
    plate_status,
)
today_routes = Blueprint("today_routes", __name__)

# Session-only information belongs to one calendar day.
DAILY_SESSION_KEYS = (
    "demo_logged_plates",
    "logged_plate_indices",
    "demo_current_plates",
    "demo_swap_context",
    "demo_swap_choices",
    "demo_plate_count",
    "demo_swap_item_ids",
    "demo_include_treat",
    "demo_active_meal",
)


def prepare_daily_session(date_str):
    """Clear yesterday's session data without deleting SQLite meals."""
    previous = session.get("demo_session_date")

    if previous is not None and previous != date_str:
        for key in DAILY_SESSION_KEYS:
            session.pop(key, None)

    session["demo_session_date"] = date_str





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
    prepare_daily_session(date_str)

    # Retrieve meals saved in SQLite for this student and date.
    database_meals = get_meals(
        username, date_str, db_path=db_path
    )

    meal_info = current_meal()
    hours_verified = False

    # Skip slow nutrition requests after the final meal.
    if meal_info["meals_left"] == 0:
        menu = pd.DataFrame(columns=MENU_COLUMNS)

    else:
        try:
            menu = get_menu(date_str)

        except Exception as error:
            current_app.logger.warning(
                "Unable to load today's menu: %s",
                error
            )
            menu = pd.DataFrame(columns=MENU_COLUMNS)

        if not current_app.testing and not menu.empty:
            posted = published_meal_status(menu)

            if posted is not None:
                meal_info = posted
                hours_verified = True

    lunch_items = filter_menu(
        menu_df=menu,
        meal=meal_info["meal"],
        diet=user["diet"],
        avoid=user["avoid"]
    )


    
    # Use the student's saved nutrition goals.
    goals = user["goals"]


    # Avoid counting meals twice when saved in SQLite.
    session_plates = session.get("demo_logged_plates", [])

    session_only_plates = [
        plate for plate in session_plates
        if not any(
            plate["items"] == meal["items"]
            and plate["totals"] == meal["totals"]
            for meal in database_meals
        )
    ]

    saved_plates = database_meals + session_only_plates

    eaten = {
        macro: sum(
            plate["totals"][macro] for plate in saved_plates
        )
        for macro in (
            "calories", "protein_g", "carbs_g", "fat_g"
        )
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


    #remember swaps while recommendations stay the same.
    swap_context = {
        "username": username,
        "date": date_str,
        "meal": meal_info["meal"],
        "treat": include_treat,
        "target": target,
        "plate_ids": [
            [
    str(item.get("recipe_id", item.get("name", "")))
    for item in plate["items"]
]
            for plate in plates
        ]
    }

    if session.get("demo_swap_context") != swap_context:
        session["demo_swap_context"] = swap_context
        session["demo_swap_choices"] = {}

    swap_choices = session.get("demo_swap_choices", {})

    # Restore previous food swaps before applying a new one.
    for key, saved_item in swap_choices.items():
        plate_i, item_i = map(int, key.split(":"))

        if (
            0 <= plate_i < len(plates)
            and 0 <= item_i < len(plates[plate_i]["items"])
        ):
            plate = plates[plate_i]
            plate["items"][item_i] = saved_item

            plate["totals"] = {
                macro: sum(food[macro] for food in plate["items"])
                for macro in (
                    "calories", "protein_g", "carbs_g", "fat_g"
                )
            }

            plate["status"] = plate_status(
                plate["totals"], target
            )

    


    # Remember how many demo plates can be selected.
    session["demo_plate_count"] = len(plates)
    session["demo_active_meal"] = meal_info["meal"]

    # Remember recipe IDs for food swaps.
    session["demo_swap_item_ids"] = [
        [
            str(item.get("recipe_id", ""))
            for item in plate["items"]
        ]
        for plate in plates
    ]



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

    #migrate older index-only demo sessions.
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

    # Display saved meals without duplicate session copies.
    logged_plates = database_meals + [
        plate for plate in logged_plates
        if not any(
            plate["items"] == meal["items"]
            and plate["totals"] == meal["totals"]
            for meal in database_meals
        )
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
        sample_meal=meal_info["meal"],
        meal_is_open=meal_info["is_open"],
        sample_menu_count=len(lunch_items),
        sample_target=target,
        plates=plates,
        logged_plates=logged_plates,
        logged_totals=logged_totals,
        daily_goals=goals,
        include_treat=include_treat,
        menu_available=not menu.empty,
        hours_verified=hours_verified,
        meal_closes_at=(meal_info["closes_at"] if hours_verified else None),
    )




@today_routes.route("/log", methods=["POST"])
def log_plate():
    """Temporarily log a recommended plate in the demo session."""

    if not session.get("username"):
        return redirect(url_for("home_routes.home"))

    current_date = datetime.now(EASTERN).strftime(
        "%Y-%m-%d"
    )

    previous_date = session.get("demo_session_date")

    if (
        previous_date is not None
        and previous_date != current_date
    ):
        prepare_daily_session(current_date)

        flash(
            "It's a new day. Please select a fresh plate.",
            "warning",
        )

        return redirect(url_for("today_routes.today"))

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

    # Check meals already saved in SQLite today.
    username = session["username"]
    date_str = datetime.now(EASTERN).strftime("%Y-%m-%d")

    db_path = current_app.config.get(
        "DATABASE_PATH", "data/hungry_hoyas.db"
    )

    database_meals = get_meals(
        username, date_str, db_path=db_path
    )

    already_logged = any(
        saved["items"] == selected_plate["items"]
        and saved["totals"] == selected_plate["totals"]
        for saved in saved_plates + database_meals
    )

    if already_logged:
        flash("You've already logged this plate.", "warning")

    else:
        # Permanently save the selected meal in SQLite.
        log_meal(
            username,
            date_str,
            session.get("demo_active_meal") or current_meal()["meal"],
            selected_plate["items"],
            selected_plate["totals"],
            db_path=db_path
        )

        saved_plates.append(selected_plate)
        session["demo_logged_plates"] = saved_plates

        # Keep the older index list for compatibility.
        logged = session.get("logged_plate_indices", [])
        logged.append(plate_index)
        session["logged_plate_indices"] = logged

        flash("Plate added to your meal log!", "success")
    

    return redirect(
        url_for(
            "today_routes.today",
            include_treat=1 if session.get("demo_include_treat") else 0
        )
    )



@today_routes.route("/swap", methods=["POST"])
def swap():
    """Swap a plate item with a POST request, then return to Today."""
    if not session.get("username"):
        return redirect(url_for("home_routes.home"))

    include_treat = request.form.get("include_treat") == "1"
    plate_index = request.form.get("swap_plate", type=int)
    item_index = request.form.get("swap_item", type=int)

    today_url = url_for(
        "today_routes.today",
        include_treat=1 if include_treat else 0,
    )

    date_str = datetime.now(EASTERN).strftime("%Y-%m-%d")
    prepare_daily_session(date_str)

    plate_ids = session.get("demo_swap_item_ids", [])
    current_plates = session.get("demo_current_plates", [])

    if (
        plate_index is None
        or item_index is None
        or not 0 <= plate_index < len(plate_ids)
        or not 0 <= plate_index < len(current_plates)
        or not 0 <= item_index < len(plate_ids[plate_index])
        or not 0 <= item_index < len(current_plates[plate_index]["items"])
    ):
        flash("Please select a valid food item.", "warning")
        return redirect(today_url)

    db_path = current_app.config.get(
        "DATABASE_PATH", "data/hungry_hoyas.db"
    )
    user = get_user(session["username"], db_path=db_path)

    if user is None:
        session.clear()
        return redirect(url_for("home_routes.home"))

    meal_info = current_meal()
    menu = get_menu(date_str)

    if not current_app.testing and not menu.empty:
        posted = published_meal_status(menu)
        if posted is not None:
            meal_info = posted

    if not meal_info["is_open"]:
        flash("Food swaps are unavailable right now.", "warning")
        return redirect(today_url)

    options = filter_menu(
        menu_df=menu,
        meal=meal_info["meal"],
        diet=user["diet"],
        avoid=user["avoid"],
    )

    recipe_id = plate_ids[plate_index][item_index]
    matches = options[
        options["recipe_id"].astype(str) == str(recipe_id)
    ]

    if matches.empty:
        flash("This food item is no longer available.", "warning")
        return redirect(today_url)

    original = matches.iloc[0].to_dict()
    plate_names = [
        item["name"]
        for item in current_plates[plate_index]["items"]
    ]

    replacement = find_swap(original, options, plate_names)

    if replacement is None:
        flash("No similar food is available.", "warning")
        return redirect(today_url)

    stored_item = {
        "recipe_id": str(
            replacement.get("recipe_id", replacement.get("name", ""))
        ),
        "name": str(replacement["name"]),
        "station": str(replacement["station"]),
        "serving_size": str(replacement["serving_size"]),
        "food_group": str(replacement.get("food_group", "")),
    }

    for macro in ("calories", "protein_g", "carbs_g", "fat_g"):
        stored_item[macro] = float(replacement[macro])

    swap_choices = session.get("demo_swap_choices", {})
    swap_choices[f"{plate_index}:{item_index}"] = stored_item
    session["demo_swap_choices"] = swap_choices

    flash("Food swapped successfully!", "success")
    return redirect(today_url)
