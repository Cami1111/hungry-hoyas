
"""Profile setup routes for HungryHoyas."""

from flask import (
    Blueprint,
    current_app,
    render_template,
    request,
    flash,
    redirect,
    session,
    url_for,
)

from sqlite3 import IntegrityError

from app.db import create_user, get_user, update_user
from app.macros import calculate_goals

profile_routes = Blueprint("profile_routes", __name__)



@profile_routes.route("/profile", methods=["GET", "POST"])
def profile():
    """Display the profile form and save student information."""

    if request.method == "GET":
        username = session.get("username")
        user = None

        if username:
            db_path = current_app.config.get(
                "DATABASE_PATH", "data/hungry_hoyas.db"
            )
            user = get_user(username, db_path=db_path)

        return render_template(
            "profile.html",
            user=user,
            editing=user is not None
        )

    username = request.form.get("username", "").strip()
    goal_mode = request.form.get("goal_mode", "")
    diet = request.form.get("diet", "")
    avoid = request.form.getlist("avoid")

    if not username:
        flash("Please enter a username.", "warning")
        return redirect(url_for("profile_routes.profile"))


    # Calculate or read the student's nutrition goals.
    try:
        if goal_mode == "manual":
            goals = {
                "calories": int(request.form["calories"]),
                "protein_g": int(request.form["protein_g"]),
                "carbs_g": int(request.form["carbs_g"]),
                "fat_g": int(request.form["fat_g"])
            }

            profile_data = {"goal_mode": "manual"}

        elif goal_mode == "calculate":
            age = int(request.form["age"])
            sex = request.form["sex"]
            height_in = float(request.form["height_in"])
            weight_lb = float(request.form["weight_lb"])
            activity = request.form["activity"]
            goal = request.form["goal"]

            if (
                age <= 0
                or height_in <= 0
                or weight_lb <= 0
                or sex not in ("female", "male")
                or activity not in (
                    "sedentary", "light", "moderate", "very"
                )
                or goal not in ("cut", "maintain", "bulk")
            ):
                raise ValueError("Invalid profile inputs")

            goals = calculate_goals(
                age=age,
                sex=sex,
                height_in=height_in,
                weight_lb=weight_lb,
                activity=activity,
                goal=goal
            )

            profile_data = {
                "goal_mode": "calculate",
                "age": age,
                "sex": sex,
                "height_in": height_in,
                "weight_lb": weight_lb,
                "activity": activity,
                "goal": goal
            }

        else:
            raise ValueError("Invalid goal mode")

        if any(value <= 0 for value in goals.values()):
            raise ValueError("Goals must be positive")

    except (ValueError, KeyError, TypeError):
        flash(
            "Please complete your nutrition goals with valid values.",
            "warning"
        )
        return redirect(url_for("profile_routes.profile"))

    # Database location.
    db_path = current_app.config.get(
        "DATABASE_PATH", "data/hungry_hoyas.db"
    )


    
    signed_in_username = session.get("username")

    if signed_in_username:
        # Existing student: update their saved profile.
        if username != signed_in_username:
            flash("You cannot change your username.", "warning")
            return redirect(url_for("profile_routes.profile"))

        if get_user(signed_in_username, db_path=db_path) is None:
            session.clear()
            flash("Profile not found. Please sign in again.", "warning")
            return redirect(url_for("home_routes.home"))

        update_user(
            signed_in_username,
            goals,
            diet,
            avoid,
            profile=profile_data,
            db_path=db_path
        )

    else:
        # New student: create their profile.
        try:
            create_user(
                username,
                goals,
                diet,
                avoid,
                profile=profile_data,
                db_path=db_path
            )

        except IntegrityError:
            flash(
                "This username already exists. Please choose another.",
                "warning"
            )
            return redirect(url_for("profile_routes.profile"))

    session["username"] = username

    flash("Your profile has been saved!", "success")

    return redirect(url_for("today_routes.today"))


