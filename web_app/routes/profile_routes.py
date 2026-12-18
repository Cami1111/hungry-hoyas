
"""Create, edit, and estimate nutrition goals for HungryHoyas profiles."""

from sqlite3 import IntegrityError

from flask import (
    Blueprint,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from app.db import create_user, get_user, update_user
from app.macros import calculate_goals

profile_routes = Blueprint("profile_routes", __name__)


def read_calculated_profile(values):
    """Validate goals and support feet/inches or legacy height_in."""

    age = int(values["age"])
    sex = values["sex"]
    weight_lb = float(values["weight_lb"])
    activity = values["activity"]
    goal = values["goal"]

    if values.get("height_ft") not in (None, ""):
        feet = int(values["height_ft"])
        inches = float(values.get("height_inches", "0"))

        if not (1 <= feet <= 8 and 0 <= inches < 12):
            raise ValueError("Invalid feet and inches")

        height_in = feet * 12 + inches

    else:
        # Older tests and clients use total inches.
        height_in = float(values["height_in"])

    if (
        not 1 <= age <= 120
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
        goal=goal,
    )

    if any(value <= 0 for value in goals.values()):
        raise ValueError("Invalid calculated nutrition goals")

    return goals, {
        "goal_mode": "calculate",
        "age": age,
        "sex": sex,
        "height_in": height_in,
        "weight_lb": weight_lb,
        "activity": activity,
        "goal": goal,
    }


@profile_routes.route("/profile/estimate", methods=["GET"])
def estimate():
    """Calculate the same goals used when saving a profile."""

    try:
        goals, _ = read_calculated_profile(request.args)

    except (KeyError, ValueError, TypeError):
        return jsonify({
            "error": "Enter valid profile information."
        }), 400

    return jsonify(goals)


@profile_routes.route("/profile", methods=["GET", "POST"])
def profile():
    """Create new profiles or edit existing saved profiles."""

    db_path = current_app.config.get(
        "DATABASE_PATH", "data/hungry_hoyas.db"
    )

    if request.method == "GET":
        signed_in_username = session.get("username")

        user = (
            get_user(signed_in_username, db_path=db_path)
            if signed_in_username else None
        )

        return render_template(
            "profile.html",
            user=user,
            editing=user is not None,
        )

    username = request.form.get("username", "").strip()
    goal_mode = request.form.get("goal_mode", "")
    diet = request.form.get("diet", "")
    avoid = request.form.getlist("avoid")

    if not username:
        flash("Please enter a username.", "warning")
        return redirect(url_for("profile_routes.profile"))

    try:
        if goal_mode == "manual":
            goals = {
                "calories": int(request.form["calories"]),
                "protein_g": int(request.form["protein_g"]),
                "carbs_g": int(request.form["carbs_g"]),
                "fat_g": int(request.form["fat_g"]),
            }

            profile_data = {"goal_mode": "manual"}

            if any(value <= 0 for value in goals.values()):
                raise ValueError("Goals must be positive")

        elif goal_mode == "calculate":
            goals, profile_data = read_calculated_profile(
                request.form
            )

        else:
            raise ValueError("Invalid goal mode")

    except (ValueError, KeyError, TypeError):
        flash(
            "Please complete your nutrition goals with valid values.",
            "warning",
        )
        return redirect(url_for("profile_routes.profile"))

    signed_in_username = session.get("username")

    if signed_in_username:
        # Update the existing student's profile.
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
            db_path=db_path,
        )

    else:
        # Register a new student.
        try:
            create_user(
                username,
                goals,
                diet,
                avoid,
                profile=profile_data,
                db_path=db_path,
            )

        except IntegrityError:
            flash(
                "This username already exists. Please choose another.",
                "warning",
            )
            return redirect(url_for("profile_routes.profile"))

    session["username"] = username

    flash("Your profile has been saved!", "success")

    # Open Today right away, then load the menu (it can be slow).
    session["show_today_loading"] = True

    return redirect(url_for("today_routes.today"))
