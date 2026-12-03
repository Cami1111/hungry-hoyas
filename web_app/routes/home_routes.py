
"""Homepage routes for HungryHoyas."""

from flask import Blueprint, render_template

home_routes = Blueprint("home_routes", __name__)


@home_routes.route("/")
def home():
    """Display the HungryHoyas homepage."""
    return render_template("home.html")


@home_routes.route("/mission")
def mission():
    """Display the HungryHoyas mission page."""
    return render_template("mission.html")

