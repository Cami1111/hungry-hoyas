
"""Tests for accurate homepage menu statistics."""

import shutil
from datetime import datetime

import pandas as pd

from app.meal_times import EASTERN
from web_app import create_app
from web_app.routes import home_routes as home_module


def test_menu_counts_listings_not_unique_foods():
    menu = pd.DataFrame([
        {
            "meal_period": "Breakfast",
            "station": "Grill",
            "name": "Eggs",
        },
        {
            "meal_period": "Lunch",
            "station": "Grill",
            "name": "Eggs",
        },
        {
            "meal_period": "Lunch",
            "station": "Produce",
            "name": "Salad",
        },
    ])

    result = home_module.summarize_menu(menu)

    assert result == {
        "meal_periods": 2,
        "stations": 2,
        "listings": 3,
    }


def test_home_displays_dynamic_counts():
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test-only-key",
        "HOME_MENU_SUMMARY_OVERRIDE": {
            "meal_periods": 2,
            "stations": 2,
            "listings": 3,
            "source": "website",
            "time_label": "7:30 PM",
        },
    })

    response = app.test_client().get("/")

    page = " ".join(
        response.get_data(as_text=True).split()
    )

    assert response.status_code == 200

    assert (
        "2 meal periods, 2 station labels, "
        "3 menu listings"
    ) in page

    assert "300+" not in page


def test_home_does_not_invent_missing_counts():
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test-only-key",
    })

    response = app.test_client().get("/")

    assert response.status_code == 200
    assert b"temporarily unavailable" in response.data
    assert b"300+" not in response.data


def test_saved_menu_fallback(tmp_path, monkeypatch):
    today = datetime.now(EASTERN).strftime(
        "%Y-%m-%d"
    )

    saved_path = tmp_path / f"menu_{today}.csv"

    shutil.copy(
        "tests/fixtures/menu_2026-11-30.csv",
        saved_path,
    )

    monkeypatch.setattr(
        home_module,
        "cache_path",
        lambda day: str(saved_path),
    )

    monkeypatch.setattr(
        home_module,
        "fetch_menu_html",
        lambda day: "blocked",
    )

    home_module._MENU_SUMMARY_CACHE.clear()

    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test-only-key",
    })

    with app.app_context():
        result = home_module.load_today_menu_summary()

    assert result["source"] == "saved"
    assert result["listings"] == 301
    assert result["meal_periods"] == 4
