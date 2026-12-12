"""Tests for published dining hours and menu outages."""

from datetime import datetime

import pandas as pd

from app.meal_times import EASTERN
from web_app.menu_schedule import published_meal_status


def sample_schedule():
    return pd.DataFrame([
        {"meal_period": "Breakfast", "meal_hours": "7am-10:30am"},
        {"meal_period": "Pre-lunch", "meal_hours": "10:30am-11am"},
        {"meal_period": "Lunch", "meal_hours": "11am-4pm"},
        {"meal_period": "Dinner", "meal_hours": "4pm-8pm"},
    ])


def test_published_dinner_hours():
    now = datetime(2026, 12, 8, 17, 30, tzinfo=EASTERN)

    result = published_meal_status(sample_schedule(), now)

    assert result["meal"] == "Dinner"
    assert result["is_open"] is True
    assert result["closes_at"] == "8 PM"
    assert result["meals_left"] == 1


def test_prelunch_is_recognized():
    now = datetime(2026, 12, 8, 10, 40, tzinfo=EASTERN)

    result = published_meal_status(sample_schedule(), now)

    assert result["meal"] == "Pre-lunch"
    assert result["is_open"] is True
    assert result["closes_at"] == "11 AM"
    assert result["meals_left"] == 2


def test_invalid_hours_are_unverified():
    menu = pd.DataFrame([
        {"meal_period": "Dinner", "meal_hours": "unknown"}
    ])

    assert published_meal_status(menu) is None


def test_dashboard_handles_menu_outage(tmp_path, monkeypatch):
    from app.db import init_db, create_user
    from web_app import create_app
    from web_app.routes import today_routes

    db_path = str(tmp_path / "outage.db")
    init_db(db_path)

    create_user(
        "outage_student",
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

    def unavailable(date_str, meal=None):
        raise ConnectionError("Hoya Eats unavailable")

    monkeypatch.setattr(today_routes, "get_menu", unavailable)

    # Simulate an open dining hall so this test checks
    # a menu outage, regardless of the actual time.
    def open_meal(now=None):
        return {
            "meal": "Lunch",
            "is_open": True,
            "closes_at": "4 PM",
            "meals_left": 2,
            "next_meal": "Dinner",
        }

    monkeypatch.setattr(
        today_routes,
        "current_meal",
        open_meal,
    )


    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
        "DATABASE_PATH": db_path,
    })

    client = app.test_client()

    with client.session_transaction() as user_session:
        user_session["username"] = "outage_student"

    response = client.get("/today")

    assert response.status_code == 200
    assert b"menu is temporarily unavailable" in response.data
