"""Check that yesterday's session meals never leak into today."""

from datetime import datetime

import pandas as pd

from app.db import (
    create_user,
    get_meals,
    init_db,
)
from app.hoyaeats import MENU_COLUMNS
from app.meal_times import EASTERN
from web_app import create_app
from web_app.routes import today_routes


def setup_client(tmp_path, monkeypatch):
    """Create a student with an old logged plate in session."""
    db_path = str(tmp_path / "rollover.db")
    init_db(db_path)

    create_user(
        "rollover_student",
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

    monkeypatch.setattr(
        today_routes,
        "get_menu",
        lambda day, meal=None: pd.DataFrame(columns=MENU_COLUMNS),
    )

    monkeypatch.setattr(
        today_routes,
        "current_meal",
        lambda: {
            "meal": "Breakfast",
            "is_open": False,
            "closes_at": None,
            "meals_left": 1,
            "next_meal": None,
        },
    )

    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
        "DATABASE_PATH": db_path,
    })

    client = app.test_client()

    old_plate = {
        "items": [{"name": "Yesterday Chicken"}],
        "totals": {
            "calories": 500,
            "protein_g": 30,
            "carbs_g": 45,
            "fat_g": 15,
        },
    }

    with client.session_transaction() as s:
        s["username"] = "rollover_student"
        s["demo_session_date"] = "2000-01-01"
        s["demo_logged_plates"] = [old_plate]
        s["demo_current_plates"] = [old_plate]
        s["logged_plate_indices"] = [0]

    return client, db_path


def test_yesterday_session_meal_not_counted(
    tmp_path, monkeypatch
):
    """Opening Today clears previous-day session meals."""
    client, _ = setup_client(tmp_path, monkeypatch)

    response = client.get("/today")

    assert response.status_code == 200
    assert b"Yesterday Chicken" not in response.data

    with client.session_transaction() as s:
        assert s["demo_logged_plates"] == []
        assert "logged_plate_indices" not in s



def test_old_plate_cannot_be_logged_after_midnight(
    tmp_path, monkeypatch
):
    """Posting yesterday's plate cannot create a new-day record."""
    client, db_path = setup_client(tmp_path, monkeypatch)

    response = client.post(
        "/log",
        data={"plate_index": "0"},
    )

    assert response.status_code == 302

    today = datetime.now(EASTERN).strftime("%Y-%m-%d")

    assert get_meals(
        "rollover_student",
        today,
        db_path=db_path,
    ) == []

    with client.session_transaction() as s:
        assert "demo_current_plates" not in s
        assert s["demo_session_date"] == today
