
"""Homepage routes for HungryHoyas."""


from flask import (
    Blueprint,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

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
    """Start a temporary demo session for HungryHoyas."""

    username = request.form.get("username", "").strip()

    if username != "teststudent":
        flash(
            "Demo mode: please enter teststudent.",
            "warning"
        )
        return redirect(url_for("home_routes.home"))

    session["username"] = username

    flash(
        "Demo mode: your profile is not saved yet.",
        "info"
    )

    return redirect(url_for("today_routes.today"))




@home_routes.route("/logout", methods=["GET"])
def logout():
    """Clear the demo session and return to the homepage."""

    session.clear()

    flash("You have signed out.", "info")

    return redirect(url_for("home_routes.home"))



