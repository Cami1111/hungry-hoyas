
"""Profile setup routes for HungryHoyas."""

from flask import (
    Blueprint,
    render_template,
    request,
    flash,
    redirect,
    url_for,
)

profile_routes = Blueprint("profile_routes", __name__)


@profile_routes.route("/profile", methods=["GET", "POST"])
def profile():
    """Display the profile form and handle submissions."""

    if request.method == "POST":
        username = request.form.get("username", "").strip()

        if not username:
            flash("Please enter a username.", "warning")
        else:
            flash(
                "Form received! Profile saving is not connected yet.",
                "info"
            )

        return redirect(url_for("profile_routes.profile"))

    return render_template("profile.html")
