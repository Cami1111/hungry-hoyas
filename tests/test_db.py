import sqlite3

import pytest

from app.db import init_db, create_user, get_user, update_user, log_meal, get_meals

GOALS = {"calories": 2200, "protein_g": 150, "carbs_g": 250, "fat_g": 70}


# came from Claude: a pytest fixture that gives each test its own throwaway database
@pytest.fixture
def db_path(tmp_path):
    path = tmp_path / "test.db"
    init_db(path)
    return path


def test_init_db_creates_tables(db_path):
    connection = sqlite3.connect(db_path)
    tables = connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
    connection.close()
    names = [row[0] for row in tables]
    assert "users" in names
    assert "meal_logs" in names


def test_init_db_twice_is_safe(db_path):
    init_db(db_path)


def test_create_and_get_user(db_path):
    create_user("hoya1", GOALS, "vegetarian", ["milk", "pork"], db_path=db_path)
    user = get_user("hoya1", db_path=db_path)
    assert user["username"] == "hoya1"
    assert user["goals"] == GOALS
    assert user["diet"] == "vegetarian"
    assert user["avoid"] == ["milk", "pork"]
    assert user["profile"] is None


def test_get_unknown_user_returns_none(db_path):
    assert get_user("nobody", db_path=db_path) is None


def test_create_duplicate_user_fails(db_path):
    create_user("hoya1", GOALS, "", [], db_path=db_path)
    with pytest.raises(sqlite3.IntegrityError):
        create_user("hoya1", GOALS, "", [], db_path=db_path)


def test_update_user(db_path):
    create_user("hoya1", GOALS, "", [], db_path=db_path)
    new_goals = {"calories": 1800, "protein_g": 140, "carbs_g": 180, "fat_g": 60}
    profile = {"age": 20, "sex": "female", "activity": "moderate", "goal": "cut"}
    update_user("hoya1", new_goals, "vegan", ["soy"], profile, db_path=db_path)
    user = get_user("hoya1", db_path=db_path)
    assert user["goals"] == new_goals
    assert user["diet"] == "vegan"
    assert user["avoid"] == ["soy"]
    assert user["profile"] == profile


def test_log_and_get_meals(db_path):
    items = [{"name": "Scrambled Eggs", "calories": 200.0}]
    totals = {"calories": 200.0, "protein_g": 17.0, "carbs_g": 0.0, "fat_g": 13.0}
    log_meal("hoya1", "2026-12-07", "Breakfast", items, totals, db_path=db_path)
    log_meal("hoya1", "2026-12-07", "Lunch", items, totals, db_path=db_path)
    log_meal("hoya1", "2026-12-08", "Breakfast", items, totals, db_path=db_path)
    log_meal("someone_else", "2026-12-07", "Dinner", items, totals, db_path=db_path)

    meals = get_meals("hoya1", "2026-12-07", db_path=db_path)
    assert len(meals) == 2
    assert meals[0] == {"meal": "Breakfast", "items": items, "totals": totals}
    assert meals[1]["meal"] == "Lunch"


def test_get_meals_empty_day(db_path):
    assert get_meals("hoya1", "2026-12-07", db_path=db_path) == []


def test_delete_logged_meal_scopes_user_and_date(db_path):
    """Undo cannot delete another user's or date's meal."""

    from app.db import (
        get_meal_ids, delete_logged_meal
    )

    items = [{"name": "Eggs"}]
    totals = {
        "calories": 200,
        "protein_g": 17,
        "carbs_g": 0,
        "fat_g": 13,
    }

    log_meal(
        "alice", "2026-12-09", "Breakfast",
        items, totals, db_path=db_path
    )
    log_meal(
        "bob", "2026-12-09", "Breakfast",
        items, totals, db_path=db_path
    )
    log_meal(
        "alice", "2026-12-08", "Breakfast",
        items, totals, db_path=db_path
    )

    meal_id = get_meal_ids(
        "alice", "2026-12-09", db_path=db_path
    )[0]

    assert not delete_logged_meal(
        "bob", "2026-12-09", meal_id, db_path=db_path
    )
    assert not delete_logged_meal(
        "alice", "2026-12-08", meal_id, db_path=db_path
    )

    assert delete_logged_meal(
        "alice", "2026-12-09", meal_id, db_path=db_path
    )

    assert not delete_logged_meal(
        "alice", "2026-12-09", meal_id, db_path=db_path
    )

    assert len(get_meals(
        "bob", "2026-12-09", db_path=db_path
    )) == 1

    assert len(get_meals(
        "alice", "2026-12-08", db_path=db_path
    )) == 1
