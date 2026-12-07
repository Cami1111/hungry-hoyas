
"""Homepage routes for HungryHoyas."""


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

home_routes = Blueprint("home_routes", __name__)


@home_routes.route("/")
def home():
    """Display the HungryHoyas homepage."""
    return render_template("home.html")


@home_routes.route("/mission")
def mission():
    """Display the HungryHoyas mission page."""
    return render_template("mission.html")





@home_routes.route("/login", methods=["POST"])
def login():
    """Sign in a student whose username exists in SQLite."""

    username = request.form.get("username", "").strip()

    # came from ChatGPT: configurable database for isolated tests.
    db_path = current_app.config.get(
        "DATABASE_PATH", "data/hungry_hoyas.db"
    )

    if not username or get_user(username, db_path=db_path) is None:
        flash(
            "Username not found. Please set up your profile.",
            "warning"
        )
        return redirect(url_for("home_routes.home"))

    # Clear any previous student's demo session data.
    session.clear()
    session["username"] = username

    flash("Welcome back!", "success")

    return redirect(url_for("today_routes.today"))





@home_routes.route("/logout", methods=["GET"])
def logout():
    """Clear the demo session and return to the homepage."""

    session.clear()

    flash("You have signed out.", "info")

    return redirect(url_for("home_routes.home"))



