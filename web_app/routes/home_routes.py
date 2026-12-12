
"""Homepage, Mission, login, and logout for HungryHoyas."""

from datetime import datetime
from pathlib import Path
from time import monotonic

from flask import (
    Blueprint,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from app.db import get_user
from app.hoyaeats import (
    cache_path,
    fetch_menu_html,
    parse_menu_html,
    read_cached_menu,
)
from app.meal_times import EASTERN, current_meal
from web_app.menu_schedule import published_meal_status


home_routes = Blueprint("home_routes", __name__)

_MENU_SUMMARY_CACHE = {}
_MENU_SUMMARY_TTL = 5 * 60


def summarize_menu(menu):
    """Count actual meal periods, stations, and menu listings."""

    required = {"meal_period", "station", "name"}

    if (
        menu is None
        or menu.empty
        or not required.issubset(menu.columns)
    ):
        return None

    rows = menu.loc[
        menu["name"].notna()
        & menu["name"].astype(str).str.strip().ne("")
    ]

    if rows.empty:
        return None

    def distinct_labels(column):
        return len({
            str(value).strip().casefold()
            for value in rows[column].dropna()
            if str(value).strip()
        })

    return {
        "meal_periods": distinct_labels("meal_period"),
        "stations": distinct_labels("station"),
        "listings": len(rows),
    }


def load_today_menu_summary():
    """Get today's menu counts, falling back to today's cache."""

    now = datetime.now(EASTERN)
    date_str = now.strftime("%Y-%m-%d")
    clock = monotonic()

    cached = _MENU_SUMMARY_CACHE.get(date_str)

    if (
        cached
        and clock - cached["checked_at"] < _MENU_SUMMARY_TTL
    ):
        return cached["summary"]

    summary = None

    try:
        html = fetch_menu_html(date_str)
        menu = parse_menu_html(html)
        counts = summarize_menu(menu)

        if counts is not None:
            summary = {
                **counts,
                "source": "website",
                "time_label": now.strftime(
                    "%I:%M %p"
                ).lstrip("0"),
            }

    except Exception as error:
        current_app.logger.warning(
            "Could not load Hoya Eats menu: %s",
            error,
        )

    if summary is None:
        try:
            path = Path(cache_path(date_str))

            if path.is_file():
                modified_at = datetime.fromtimestamp(
                    path.stat().st_mtime,
                    tz=EASTERN,
                )

                if modified_at.date() == now.date():
                    saved_menu = read_cached_menu(path)
                    counts = summarize_menu(saved_menu)

                    if counts is not None:
                        summary = {
                            **counts,
                            "source": "saved",
                            "time_label": modified_at.strftime(
                                "%I:%M %p"
                            ).lstrip("0"),
                        }

        except Exception as error:
            current_app.logger.warning(
                "Could not read saved menu: %s",
                error,
            )

    _MENU_SUMMARY_CACHE[date_str] = {
        "checked_at": clock,
        "summary": summary,
    }

    for other_date in list(_MENU_SUMMARY_CACHE):
        if other_date != date_str:
            del _MENU_SUMMARY_CACHE[other_date]

    return summary


def homepage_dining_status(now):
    """Use cached posted hours, or the normal dining schedule."""
    try:
        cache = Path(cache_path(now.strftime("%Y-%m-%d")))

        if cache.is_file():
            modified = datetime.fromtimestamp(
                cache.stat().st_mtime,
                tz=EASTERN
            )

            if modified.date() == now.date():
                posted = published_meal_status(
                    read_cached_menu(cache),
                    now=now
                )

                if posted is not None:
                    return posted

    except Exception as error:
        current_app.logger.warning(
            "Could not check cached meal hours: %s",
            error
        )

    return current_meal(now=now)


@home_routes.route("/")
def home():
    """Show menu counts only during meal service."""
    now = datetime.now(EASTERN)

    status = current_app.config.get(
        "HOME_DINING_STATUS_OVERRIDE"
    )

    if status is None:
        status = (
            {"is_open": True, "meals_left": 1}
            if current_app.testing
            else homepage_dining_status(now)
        )

    summary = None

    if status["is_open"]:
        summary = current_app.config.get(
            "HOME_MENU_SUMMARY_OVERRIDE"
        )

        if summary is None and not current_app.testing:
            summary = load_today_menu_summary()

    return render_template(
        "home.html",
        menu_summary=summary,
        dining_is_open=status["is_open"],
        service_finished=status.get("meals_left", 1) == 0,
        menu_date_label=(
            f"{now.strftime('%B')} {now.day}, {now.year}"
        ),
    )


@home_routes.route("/mission")
def mission():
    """Display the mission page."""
    return render_template("mission.html")


@home_routes.route("/login", methods=["POST"])
def login():
    """Sign in an existing student."""

    username = request.form.get(
        "username", ""
    ).strip()

    db_path = current_app.config.get(
        "DATABASE_PATH",
        "data/hungry_hoyas.db",
    )

    if (
        not username
        or get_user(username, db_path=db_path) is None
    ):
        flash(
            "Username not found. Please set up your profile.",
            "warning",
        )
        return redirect(url_for("home_routes.home"))

    session.clear()
    session["username"] = username

    flash("Welcome back!", "success")

    return redirect(url_for("today_routes.today"))


@home_routes.route("/logout", methods=["GET"])
def logout():
    """Sign out without deleting saved profiles or meals."""

    session.clear()
    flash("You have signed out.", "info")

    return redirect(url_for("home_routes.home"))
