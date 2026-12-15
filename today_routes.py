"""Today page routes for HungryHoyas."""

from datetime import datetime
from hmac import compare_digest
from secrets import token_urlsafe
from pathlib import Path
from datetime import datetime, timedelta

import pandas as pd

from flask import (
    current_app,
    Blueprint,
    flash,
    get_flashed_messages,
    redirect,
    render_template,
    request,
    session,
    url_for,
)


from app.db import (
    get_user,
    get_meals,
    log_meal,
    get_meal_ids,
    delete_logged_meal,
)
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
    "demo_undo_token",
    "demo_active_meal",
)


def prepare_daily_session(date_str):
    """Clear yesterday's session data without deleting SQLite meals."""
    previous = session.get("demo_session_date")

    if previous is not None and previous != date_str:
        for key in DAILY_SESSION_KEYS:
            session.pop(key, None)

    session["demo_session_date"] = date_str





def snapshot_plate(plate):
    """Create a session-safe meal with individual food details."""
    items = []

    for item in plate["items"]:
        food = {
            "name": str(item["name"]),
        }

        for key in (
            "recipe_id", "station",
            "serving_size", "food_group"
        ):
            if (
                item.get(key) is not None
                and pd.notna(item[key])
            ):
                food[key] = str(item[key])

        for key in (
            "calories", "protein_g",
            "carbs_g", "fat_g"
        ):
            if (
                item.get(key) is not None
                and pd.notna(item[key])
            ):
                food[key] = float(item[key])

        items.append(food)

    return {
        "items": items,
        "totals": {
            macro: float(plate["totals"][macro])
            for macro in (
                "calories", "protein_g",
                "carbs_g", "fat_g"
            )
        },
    }


def load_service_menu(date_str, meal_info):
    """Load current-meal nutrition and published meal hours."""
    requested_meal = meal_info["meal"]

    # The fallback schedule leaves a gap before Lunch.
    # Check Hoya Eats' separate Pre-lunch service first.
    if (
        requested_meal == "Lunch"
        and not meal_info["is_open"]
    ):
        requested_meal = "Pre-lunch"

    menu = get_menu(
        date_str,
        meal=requested_meal,
    )

    posted = None

    if not current_app.testing and not menu.empty:
        posted = published_meal_status(menu)

        if (
            posted is not None
            and posted["is_open"]
            and posted["meal"] != requested_meal
        ):
            menu = get_menu(
                date_str,
                meal=posted["meal"],
            )

    return menu, posted


def meal_already_saved(plates, meal_name):
    """Check whether this meal was logged today."""
    return bool(meal_name) and any(
        str(plate.get("meal", "")).casefold()
        == str(meal_name).casefold()
        for plate in plates
    )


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


    # After a profile save, show a short loading page first, so the
    # student is on Today while the menu loads.
    if session.pop("show_today_loading", False):
        messages = get_flashed_messages(with_categories=True)
        page = render_template("today_loading.html")

        # Keep the saved message for the full Today page.
        for category, message in messages:
            flash(message, category)

        return page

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
            menu, posted = load_service_menu(
                date_str, meal_info
            )

        except Exception as error:
            current_app.logger.warning(
                "Unable to load today's menu: %s",
                error,
            )
            menu = pd.DataFrame(columns=MENU_COLUMNS)
            posted = None

        if posted is not None:
            meal_info = posted
            hours_verified = True

    lunch_items = filter_menu(
        menu_df=menu,
        meal=meal_info["meal"],
        diet=user["diet"],
        avoid=user["avoid"]
    )

    # Pre-lunch is a separate limited Hoya Eats service.
    is_prelunch = (
        str(meal_info["meal"]).strip().casefold()
        == "pre-lunch"
    )

    pre_lunch_items = (
        lunch_items.to_dict("records")
        if is_prelunch else []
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

    meal_is_logged = meal_already_saved(
        saved_plates, meal_info["meal"]
    )

    target_meal = (
        meal_info.get("next_meal")
        if meal_is_logged or is_prelunch
        else meal_info["meal"]
    )

    remaining_meals = max(
        1,
        meal_info["meals_left"] - int(
            meal_is_logged and not is_prelunch
        )
    )

    target = meal_target(
        goals,
        eaten,
        meals_left=remaining_meals
    )

    if meal_is_logged:
        target = {
            macro: max(0, value)
            for macro, value in target.items()
        }

   
    # Check whether the student requested a dessert.
    include_treat = request.args.get("include_treat") == "1"
    session["demo_include_treat"] = include_treat

    if (
        include_treat
        and meal_info["is_open"]
        and not lunch_items.empty
        and not lunch_items["station"].astype(str)
            .str.strip().str.casefold().eq("sweets").any()
    ):
        if is_prelunch:
            flash(
                "No eligible sweets are available during "
                "Pre-lunch. Showing regular picks instead.",
                "warning",
            )
        else:
            flash(
                "No sweet treats match your dietary preferences "
                "or allergen exclusions. Uncheck Add a sweet "
                "treat to see regular plates.",
                "warning",
            )


    # Hide this meal's alternatives once it is logged.
    if meal_info["is_open"] and not meal_is_logged:
        plates = recommend_plates(
            options_df=lunch_items,
            target=target,
            n=3,
            include_treat=include_treat,
            meal=meal_info["meal"]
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
        snapshot_plate(plate) for plate in plates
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

    # Identify the individual saved meals for Undo.
    if database_meals:
        stored_ids = get_meal_ids(
            username, date_str, db_path=db_path
        )

        for stored_meal, stored_id in zip(
            database_meals, stored_ids
        ):
            stored_meal["log_id"] = stored_id

    # Calculate nutrition totals from logged demo plates.
    macros = ["calories", "protein_g", "carbs_g", "fat_g"]

    logged_totals = {
        macro: sum(
            plate["totals"][macro] for plate in logged_plates
        )
        for macro in macros
    }


    
    undo_token = session.get("demo_undo_token")

    if not undo_token:
        undo_token = token_urlsafe(24)
        session["demo_undo_token"] = undo_token

    return render_template(
        "today.html",
        username=username,
        sample_meal=meal_info["meal"],
        meal_is_open=meal_info["is_open"],
        sample_menu_count=len(lunch_items),
        sample_target=target,
        target_meal=target_meal,
        undo_token=undo_token,
        meal_is_logged=meal_is_logged,
        is_prelunch=is_prelunch,
        pre_lunch_items=pre_lunch_items,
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
    """Confirm at most one plate per user, date and meal."""
    username = session.get("username")

    if not username:
        return redirect(url_for("home_routes.home"))

    date_str = datetime.now(EASTERN).strftime("%Y-%m-%d")
    previous_date = session.get("demo_session_date")

    if previous_date is not None and previous_date != date_str:
        prepare_daily_session(date_str)

        flash(
            "It's a new day. Please select a fresh plate.",
            "warning",
        )

        return redirect(url_for("today_routes.today"))

    today_url = url_for(
        "today_routes.today",
        include_treat=(
            1 if session.get("demo_include_treat") else 0
        ),
    )

    active_meal = session.get("demo_active_meal")

    if not active_meal:
        flash(
            "Please load a current recommendation first.",
            "warning",
        )
        return redirect(today_url)

    db_path = current_app.config.get(
        "DATABASE_PATH", "data/hungry_hoyas.db"
    )

    database_meals = get_meals(
        username,
        date_str,
        db_path=db_path,
    )

    session_meals = session.get("demo_logged_plates", [])

    # Block further logs for this meal before
    # checking the selected recommendation index.
    if meal_already_saved(
        database_meals + session_meals,
        active_meal,
    ):
        flash(
            f"You've already logged a plate for {active_meal}. "
            "Only one plate can be logged per meal.",
            "warning",
        )
        return redirect(today_url)

    plate_index = request.form.get(
        "plate_index", type=int
    )

    current_plates = session.get(
        "demo_current_plates", []
    )

    if (
        plate_index is None
        or not 0 <= plate_index < len(current_plates)
    ):
        flash(
            "Please select a valid plate.",
            "warning",
        )
        return redirect(today_url)

    selected_plate = current_plates[plate_index]

    # Save the chosen meal permanently.
    log_meal(
        username,
        date_str,
        active_meal,
        selected_plate["items"],
        selected_plate["totals"],
        db_path=db_path,
    )

    # Preserve its meal label in session snapshots.
    session["demo_logged_plates"] = session_meals + [
        {
            "meal": active_meal,
            "items": selected_plate["items"],
            "totals": selected_plate["totals"],
        }
    ]

    indices = session.get(
        "logged_plate_indices", []
    )
    indices.append(plate_index)
    session["logged_plate_indices"] = indices

    flash(
        "Plate added to your meal log!",
        "success",
    )

    return redirect(today_url)


@today_routes.route("/unlog", methods=["POST"])
def unlog_plate():
    """Remove one logged meal so another can be selected."""

    username = session.get("username")

    if not username:
        return redirect(url_for("home_routes.home"))

    today_url = url_for(
        "today_routes.today",
        include_treat=(
            1 if session.get("demo_include_treat") else 0
        ),
    )

    date_str = datetime.now(EASTERN).strftime("%Y-%m-%d")

    if session.get("demo_session_date") != date_str:
        prepare_daily_session(date_str)

        flash(
            "Only today's meals can be undone.",
            "warning",
        )
        return redirect(today_url)

    expected = session.get("demo_undo_token", "")
    received = request.form.get("undo_token", "")

    if not expected or not compare_digest(
        str(expected), str(received)
    ):
        flash(
            "Please refresh and try Undo again.",
            "warning",
        )
        return redirect(today_url)

    log_id = request.form.get("log_id", type=int)

    db_path = current_app.config.get(
        "DATABASE_PATH", "data/hungry_hoyas.db"
    )

    ids = get_meal_ids(
        username, date_str, db_path=db_path
    )

    if log_id is None or log_id not in ids:
        flash(
            "That logged meal is no longer available.",
            "warning",
        )
        return redirect(today_url)

    saved = get_meals(
        username, date_str, db_path=db_path
    )
    selected = saved[ids.index(log_id)]

    removed = delete_logged_meal(
        username,
        date_str,
        log_id,
        db_path=db_path,
    )

    if not removed:
        flash(
            "Could not remove that meal.",
            "warning",
        )
        return redirect(today_url)

    # Remove only the matching session copy.
    session_meals = session.get(
        "demo_logged_plates", []
    )

    remaining = []
    removed_copy = False

    for meal in session_meals:
        matches = (
            meal.get("items") == selected["items"]
            and meal.get("totals") == selected["totals"]
            and meal.get(
                "meal", selected["meal"]
            ) == selected["meal"]
        )

        if matches and not removed_copy:
            removed_copy = True
            continue

        remaining.append(meal)

    session["demo_logged_plates"] = remaining

    # Clear stale recommendations and swap selections.
    for key in (
        "logged_plate_indices",
        "demo_swap_choices",
        "demo_swap_context",
        "demo_current_plates",
        "demo_swap_item_ids",
        "demo_active_meal",
    ):
        session.pop(key, None)

    flash(
        "Meal removed. You can choose another plate.",
        "success",
    )

    return redirect(today_url)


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

    try:
        menu, posted = load_service_menu(
            date_str, meal_info
        )

    except Exception as error:
        current_app.logger.warning(
            "Unable to load menu for food swap: %s",
            error,
        )
        flash(
            "The live menu is temporarily unavailable. "
            "Please try again.",
            "warning",
        )
        return redirect(today_url)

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
