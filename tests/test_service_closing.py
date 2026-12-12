"""Check Homepage and Today behavior after closing."""

from app.db import init_db, create_user
from web_app import create_app
from web_app.routes import home_routes, today_routes


SUMMARY = {
    "meal_periods": 4,
    "stations": 17,
    "listings": 298,
    "source": "website",
    "time_label": "7:30 PM",
}


def test_home_closed_hides_menu_statistics():
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
        "HOME_MENU_SUMMARY_OVERRIDE": SUMMARY,
        "HOME_DINING_STATUS_OVERRIDE": {
            "is_open": False,
            "meals_left": 0,
        },
    })

    page = app.test_client().get("/").get_data(
        as_text=True
    )

    assert "Leo's is closed right now." in page
    assert "298 menu listings" not in page
    assert "tomorrow's menu" in page


def test_open_home_still_shows_actual_counts():
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
        "HOME_MENU_SUMMARY_OVERRIDE": SUMMARY,
        "HOME_DINING_STATUS_OVERRIDE": {
            "is_open": True,
            "meals_left": 2,
        },
    })

    page = " ".join(
        app.test_client().get("/")
        .get_data(as_text=True).split()
    )

    assert "Menu requested for" in page
    assert (
        "4 meal periods, 17 station labels, "
        "298 menu listings"
    ) in page


def test_closed_home_does_not_fetch_menu(monkeypatch):
    def should_not_fetch():
        raise AssertionError(
            "Homepage fetched menu after closing"
        )

    monkeypatch.setattr(
        home_routes,
        "load_today_menu_summary",
        should_not_fetch,
    )

    app = create_app({
        "TESTING": False,
        "SECRET_KEY": "test",
        "HOME_DINING_STATUS_OVERRIDE": {
            "is_open": False,
            "meals_left": 0,
        },
    })

    response = app.test_client().get("/")

    assert response.status_code == 200


def test_today_after_dinner_skips_slow_fetch(
    tmp_path, monkeypatch
):
    db_path = str(tmp_path / "closed.db")
    init_db(db_path)

    create_user(
        "closing_test",
        {
            "calories": 2200,
            "protein_g": 150,
            "carbs_g": 250,
            "fat_g": 70,
        },
        "",
        [],
        db_path=db_path,
    )

    def should_not_fetch(_date):
        raise AssertionError(
            "Today fetched nutrition after closing"
        )

    def closed_meal():
        return {
            "meal": "Breakfast",
            "is_open": False,
            "closes_at": None,
            "meals_left": 0,
            "next_meal": None,
        }

    monkeypatch.setattr(
        today_routes, "get_menu", should_not_fetch
    )
    monkeypatch.setattr(
        today_routes, "current_meal", closed_meal
    )

    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
        "DATABASE_PATH": db_path,
    })

    client = app.test_client()

    with client.session_transaction() as s:
        s["username"] = "closing_test"

    response = client.get("/today")

    assert response.status_code == 200
    assert b"Leo's is currently closed." in response.data
