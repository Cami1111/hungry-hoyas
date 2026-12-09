
from http import client

import pytest

from web_app import create_app


@pytest.fixture(autouse=True)
def sample_profile_for_demo_today(monkeypatch):
    """Keep older Today tests separate from the real database."""
    from app.db import get_user as real_get_user

    def lookup_student(username, db_path="data/hungry_hoyas.db"):
        if (
            username == "teststudent"
            and db_path == "data/hungry_hoyas.db"
        ):
            return {
                "username": "teststudent",
                "goals": {
                    "calories": 2200,
                    "protein_g": 150,
                    "carbs_g": 250,
                    "fat_g": 70
                },
                "diet": "",
                "avoid": [],
                "profile": None
            }

        return real_get_user(username, db_path=db_path)

    monkeypatch.setattr(
        "web_app.routes.today_routes.get_user",
        lookup_student
    )

    from app.db import get_meals as real_get_meals

    def lookup_meals(username, date_str, db_path="data/hungry_hoyas.db"):
        """Keep demo tests separate from saved meal records."""
        if (
            username == "teststudent"
            and db_path == "data/hungry_hoyas.db"
        ):
            return []

        return real_get_meals(
            username, date_str, db_path=db_path
        )

    monkeypatch.setattr(
        "web_app.routes.today_routes.get_meals",
        lookup_meals
    )

    from app.db import log_meal as real_log_meal

    def save_test_meal(
        username, date_str, meal, items, totals,
        db_path="data/hungry_hoyas.db"
    ):
        """Keep older demo tests out of the real database."""
        if (
            username == "teststudent"
            and db_path == "data/hungry_hoyas.db"
        ):
            return

        return real_log_meal(
            username, date_str, meal, items, totals,
            db_path=db_path
        )

    monkeypatch.setattr(
        "web_app.routes.today_routes.log_meal",
        save_test_meal
    )


@pytest.fixture(autouse=True)
def sample_menu_and_meal_for_today(monkeypatch):
    """Keep Today tests independent of live menus and time."""
    from pathlib import Path
    import pandas as pd

    sample_path = (
        Path(__file__).parent
        / "fixtures"
        / "menu_2026-11-30.csv"
    )

    def fake_get_menu(date_str):
        """Return sample menu data instead of fetching online."""
        return pd.read_csv(
            sample_path,
            dtype={"recipe_id": str}
        )

    def fake_current_meal(now=None):
        """Use a fixed Lunch period during testing."""
        return {
            "meal": "Lunch",
            "is_open": True,
            "closes_at": "4 pm",
            "meals_left": 2,
            "next_meal": "Dinner"
        }

    monkeypatch.setattr(
        "web_app.routes.today_routes.get_menu",
        fake_get_menu
    )
    monkeypatch.setattr(
        "web_app.routes.today_routes.current_meal",
        fake_current_meal
    )


def test_homepage_loads():
    """Check that the app starts and serves the homepage."""
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test-only-key",
    })

    response = app.test_client().get("/")

    assert response.status_code == 200
    assert b"HungryHoyas" in response.data


# using pytest.raises to check missing configuration.
def test_secret_key_is_required():
    """Check that the app requires a configured secret key."""
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app({
            "TESTING": True,
            "SECRET_KEY": None,
        })


def test_mission_page():
    """Check that the Mission page loads correctly."""
    from web_app import create_app

    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test"
    })

    client = app.test_client()
    response = client.get("/mission")

    assert response.status_code == 200
    assert b"Our Mission" in response.data


def test_profile_submission(tmp_path):
    """Check that a student profile saves to SQLite."""
    from app.db import get_user, init_db

    # Use a separate test database.
    db_path = str(tmp_path / "hungry_hoyas_test.db")
    init_db(db_path)

    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
        "DATABASE_PATH": db_path
    })

    client = app.test_client()

    response = client.post(
        "/profile",
        data={
            "username": "teststudent",
            "goal_mode": "manual",
            "calories": "2200",
            "protein_g": "150",
            "carbs_g": "250",
            "fat_g": "70",
            "diet": "vegan",
            "avoid": ["milk", "egg"]
        }
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/today")

    saved = get_user("teststudent", db_path=db_path)

    assert saved is not None
    assert saved["goals"] == {
        "calories": 2200,
        "protein_g": 150,
        "carbs_g": 250,
        "fat_g": 70
    }
    assert saved["diet"] == "vegan"
    assert saved["avoid"] == ["milk", "egg"]

    with client.session_transaction() as user_session:
        assert user_session["username"] == "teststudent"


def test_profile_calculated_goals(tmp_path):
    """Check that calculated nutrition goals save to SQLite."""
    from app.db import get_user, init_db
    from app.macros import calculate_goals
    from web_app import create_app

    db_path = str(tmp_path / "calculated_profile.db")
    init_db(db_path)

    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
        "DATABASE_PATH": db_path
    })

    client = app.test_client()

    response = client.post(
        "/profile",
        data={
            "username": "calculatedstudent",
            "goal_mode": "calculate",
            "age": "20",
            "sex": "female",
            "height_in": "65",
            "weight_lb": "140",
            "activity": "moderate",
            "goal": "maintain",
            "diet": "vegetarian",
            "avoid": ["soy", "sesame"]
        }
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/today")

    saved = get_user("calculatedstudent", db_path=db_path)

    expected_goals = calculate_goals(
        age=20,
        sex="female",
        height_in=65,
        weight_lb=140,
        activity="moderate",
        goal="maintain"
    )

    assert saved is not None
    assert saved["goals"] == expected_goals
    assert saved["diet"] == "vegetarian"
    assert saved["avoid"] == ["soy", "sesame"]
    assert saved["profile"]["goal_mode"] == "calculate"

    with client.session_transaction() as user_session:
        assert user_session["username"] == "calculatedstudent"


def test_profile_duplicate_username(tmp_path):
    """Check that duplicate usernames are rejected."""
    from app.db import get_user, init_db
    from web_app import create_app

    db_path = str(tmp_path / "duplicate_profiles.db")
    init_db(db_path)

    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
        "DATABASE_PATH": db_path
    })

    client = app.test_client()

    profile_data = {
        "username": "sameuser",
        "goal_mode": "manual",
        "calories": "2200",
        "protein_g": "150",
        "carbs_g": "250",
        "fat_g": "70",
        "diet": "vegan",
        "avoid": ["milk"]
    }

    # First registration should succeed.
    response = client.post("/profile", data=profile_data)
    assert response.status_code == 302

    # A different student tries to use the same username.
    other_client = app.test_client()

    duplicate_data = {
        **profile_data,
        "calories": "1900"
    }

    response = other_client.post(
        "/profile",
        data=duplicate_data,
        follow_redirects=True
    )

    assert response.status_code == 200
    assert b"This username already exists" in response.data

    # Original profile must remain unchanged.
    saved = get_user("sameuser", db_path=db_path)
    assert saved["goals"]["calories"] == 2200

    # The second student should not be signed in.
    with other_client.session_transaction() as user_session:
        assert "username" not in user_session


def test_today_uses_saved_profile(tmp_path):
    """Check Today uses saved nutrition and dietary preferences."""
    from unittest.mock import patch
    from app.db import create_user, init_db
    from app.recommender import filter_menu

    db_path = str(tmp_path / "today_profile.db")
    init_db(db_path)

    goals = {
        "calories": 1850,
        "protein_g": 120,
        "carbs_g": 215,
        "fat_g": 55
    }

    create_user(
        "savedstudent",
        goals,
        "vegetarian",
        ["milk", "egg"],
        db_path=db_path
    )

    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
        "DATABASE_PATH": db_path
    })

    client = app.test_client()

    with client.session_transaction() as user_session:
        user_session["username"] = "savedstudent"

    with patch(
        "web_app.routes.today_routes.filter_menu",
        wraps=filter_menu
    ) as filter_mock:
        with patch(
            "web_app.routes.today_routes.recommend_plates",
            return_value=[]
        ):
            response = client.get("/today")

    page = " ".join(response.get_data(as_text=True).split())

    assert response.status_code == 200
    assert "0 cal / 1850 cal" in page
    assert "0 g / 120 g" in page

    assert filter_mock.call_args.kwargs["diet"] == "vegetarian"
    assert filter_mock.call_args.kwargs["avoid"] == ["milk", "egg"]


def test_today_page():
    """Check that the Today page requires a signed-in user."""
    from web_app import create_app

    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test"
    })

    client = app.test_client()

    # Visitors without a session return to the homepage.
    response = client.get("/today")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/")

    # Simulate a signed-in student.
    with client.session_transaction() as session:
        session["username"] = "teststudent"

    response = client.get("/today")

    assert response.status_code == 200
    assert b"Your Today Dashboard" in response.data
    assert b"Welcome back, teststudent!" in response.data


def test_today_recommendation_cards():
    """Check recommendation cards and the empty-results message."""
    from unittest.mock import patch
    from web_app import create_app

    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test"
    })

    client = app.test_client()

    with client.session_transaction() as session:
        session["username"] = "teststudent"

    sample_plate = {
        "items": [
            {
                "name": "Grilled Chicken Breast",
                "station": "Grill",
                "serving_size": "4 oz",
                "calories": 180
            },
            {
                "name": "Garlic Broccoli",
                "station": "Vegetables",
                "serving_size": "1 cup",
                "calories": 60
            },
            {
                "name": "Brown Rice",
                "station": "Sides",
                "serving_size": "1 cup",
                "calories": 200
            }
        ],
        "totals": {
            "calories": 440,
            "protein_g": 41,
            "carbs_g": 55,
            "fat_g": 7
        },
        "score": 1.25,
        "status": {
            "label": "Off track",
            "color": "danger"
        }
    }

    # Check that a recommendation card appears.
    with patch(
        "web_app.routes.today_routes.recommend_plates",
        return_value=[sample_plate]
    ):
        response = client.get("/today")

    assert response.status_code == 200
    assert b"Option 1" in response.data
    assert b"Grilled Chicken Breast" in response.data
    assert b"Plate Totals" in response.data
    assert b"Off track" in response.data

    # Check the message when no balanced plates are available.
    with patch(
        "web_app.routes.today_routes.recommend_plates",
        return_value=[]
    ):
        response = client.get("/today")

    assert response.status_code == 200
    assert b"No balanced plates could be built" in response.data


def test_login_existing_student(tmp_path):
    """Check that existing students can log in using SQLite."""
    from app.db import create_user, init_db

    # Keep test students out of the real database.
    db_path = str(tmp_path / "login_test.db")
    init_db(db_path)

    goals = {
        "calories": 2200,
        "protein_g": 150,
        "carbs_g": 250,
        "fat_g": 70
    }

    # Create a student in the test database.
    create_user(
        "teststudent",
        goals,
        "",
        [],
        db_path=db_path
    )

    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
        "DATABASE_PATH": db_path
    })

    client = app.test_client()

    # Unknown usernames should be rejected.
    response = client.post(
        "/login",
        data={"username": "unknown"},
        follow_redirects=True
    )

    assert response.status_code == 200
    assert b"Username not found" in response.data

    # Existing students should be able to sign in.
    response = client.post(
        "/login",
        data={"username": "teststudent"}
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/today")

    with client.session_transaction() as user_session:
        assert user_session["username"] == "teststudent"


def test_demo_meal_logging():
    """Check that a demo plate can be logged only once."""
    from web_app import create_app

    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test"
    })

    client = app.test_client()

    # Simulate a signed-in student.
    with client.session_transaction() as user_session:
        user_session["username"] = "teststudent"

    # Load recommendations before selecting a plate.
    response = client.get("/today")
    assert response.status_code == 200
    assert b"Option 1" in response.data

    # Log the first recommended plate.
    response = client.post(
        "/log",
        data={"plate_index": "0"},
        follow_redirects=True
    )

    assert response.status_code == 200
    assert b"Plate added to your meal log!" in response.data
    assert b"Logged Plate 1" in response.data

    # Check that the selection was stored in the session.
    with client.session_transaction() as user_session:
        assert user_session["logged_plate_indices"] == [0]

    # Restore the original plate to test duplicate protection.
    with client.session_transaction() as user_session:
        user_session["demo_current_plates"] = [
            user_session["demo_logged_plates"][0]
        ]

    # Logging the same plate again should show a warning.
    response = client.post(
        "/log",
        data={"plate_index": "0"},
        follow_redirects=True
    )

    assert b"already logged this plate" in response.data


def test_demo_daily_progress():
    """Check daily progress from a logged demo plate."""
    from unittest.mock import patch
    from web_app import create_app

    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test"
    })

    client = app.test_client()

    sample_plate = {
        "items": [{
            "name": "Sample Chicken",
            "station": "Grill",
            "serving_size": "4 oz",
            "calories": 440
        }],
        "totals": {
            "calories": 440,
            "protein_g": 30,
            "carbs_g": 50,
            "fat_g": 14
        },
        "score": 0.5,
        "status": {
            "label": "On track",
            "color": "success"
        }
    }

    with client.session_transaction() as user_session:
        user_session["username"] = "teststudent"
        user_session["logged_plate_indices"] = [0]

    with patch(
        "web_app.routes.today_routes.recommend_plates",
        return_value=[sample_plate]
    ):
        response = client.get("/today")

    page = " ".join(response.get_data(as_text=True).split())

    assert response.status_code == 200
    assert "Logged Plate 1" in page
    assert "440 cal / 2200 cal" in page
    assert "30 g / 150 g" in page
    assert "50 g / 250 g" in page
    assert "14 g / 70 g" in page
    assert page.count("20% of daily goal") == 4


def test_logout():
    """Check that logout clears the student's demo session."""
    from web_app import create_app

    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test"
    })

    client = app.test_client()

    # Simulate a student with a logged meal.
    with client.session_transaction() as user_session:
        user_session["username"] = "teststudent"
        user_session["logged_plate_indices"] = [0]

    # Log out and return to the homepage.
    response = client.get(
        "/logout",
        follow_redirects=True
    )

    assert response.status_code == 200
    assert b"You have signed out." in response.data

    # Confirm the demo session was cleared.
    with client.session_transaction() as user_session:
        assert "username" not in user_session
        assert "logged_plate_indices" not in user_session

    # The Today page should now require login again.
    response = client.get("/today")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/")


def test_logged_plate_stays_saved():
    """Check logged meals do not change with new recommendations."""
    from unittest.mock import patch
    from web_app import create_app

    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test"
    })

    client = app.test_client()

    original_plate = {
        "items": [{
            "name": "Original Chicken",
            "station": "Grill",
            "serving_size": "4 oz",
            "calories": 440
        }],
        "totals": {
            "calories": 440,
            "protein_g": 30,
            "carbs_g": 50,
            "fat_g": 14
        },
        "score": 0.5,
        "status": {
            "label": "On track",
            "color": "success"
        }
    }

    new_plate = {
        "items": [{
            "name": "New Turkey",
            "station": "Grill",
            "serving_size": "4 oz",
            "calories": 320
        }],
        "totals": {
            "calories": 320,
            "protein_g": 28,
            "carbs_g": 25,
            "fat_g": 10
        },
        "score": 0.6,
        "status": {
            "label": "Slightly off track",
            "color": "warning"
        }
    }

    with client.session_transaction() as user_session:
        user_session["username"] = "teststudent"

    # Display and log the original recommendation.
    with patch(
        "web_app.routes.today_routes.recommend_plates",
        return_value=[original_plate]
    ):
        assert client.get("/today").status_code == 200

        response = client.post(
            "/log", data={"plate_index": "0"}
        )

        assert response.status_code == 302

    # Change the recommendations.
    with patch(
        "web_app.routes.today_routes.recommend_plates",
        return_value=[new_plate]
    ):
        response = client.get("/today")

    page = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "Logged Plate 1" in page
    assert "Original Chicken" in page
    assert "New Turkey" in page

    # The original meal must still be saved.
    with client.session_transaction() as user_session:
        saved = user_session["demo_logged_plates"]

        assert saved[0]["items"][0]["name"] == "Original Chicken"
        assert saved[0]["totals"]["calories"] == 440


def test_sweet_treat_logging():
    """Check logged dessert plates survive recommendation changes."""
    from unittest.mock import patch
    from web_app import create_app

    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test"
    })

    client = app.test_client()

    chicken = {
        "name": "Grilled Chicken",
        "station": "Grill",
        "serving_size": "4 oz",
        "calories": 180
    }

    broccoli = {
        "name": "Garlic Broccoli",
        "station": "Vegetables",
        "serving_size": "1 cup",
        "calories": 60
    }

    dessert_plate = {
        "items": [
            chicken,
            broccoli,
            {
                "name": "Boston Cream Parfait",
                "station": "Sweets",
                "serving_size": "1 each",
                "calories": 190
            }
        ],
        "totals": {
            "calories": 430,
            "protein_g": 40,
            "carbs_g": 36,
            "fat_g": 13
        },
        "score": 0.5,
        "status": {
            "label": "On track",
            "color": "success"
        }
    }

    plain_plate = {
        "items": [
            chicken,
            broccoli,
            {
                "name": "Brown Rice",
                "station": "Sides",
                "serving_size": "1 cup",
                "calories": 200
            }
        ],
        "totals": {
            "calories": 440,
            "protein_g": 41,
            "carbs_g": 55,
            "fat_g": 7
        },
        "score": 0.6,
        "status": {
            "label": "Slightly off track",
            "color": "warning"
        }
    }

    def fake_recommendations(**kwargs):
        """Return different demo plates for each treat mode."""
        if kwargs["include_treat"]:
            return [dessert_plate]
        return [plain_plate]

    with client.session_transaction() as user_session:
        user_session["username"] = "teststudent"

    with patch(
        "web_app.routes.today_routes.recommend_plates",
        side_effect=fake_recommendations
    ):
        # Turn Sweet Treat ON and log the dessert plate.
        response = client.get("/today?include_treat=1")
        assert response.status_code == 200

        response = client.post(
            "/log",
            data={"plate_index": "0"},
            follow_redirects=True
        )

        assert response.status_code == 200
        assert b"Logged Plate 1" in response.data

        # Turn Sweet Treat OFF.
        response = client.get("/today")
        page = response.get_data(as_text=True)

        assert "Boston Cream Parfait" in page
        assert "Brown Rice" in page

        # The new Option 1 is different and can also be logged.
        response = client.post(
            "/log",
            data={"plate_index": "0"},
            follow_redirects=True
        )

        assert b"Logged Plate 2" in response.data

    # Both original meal snapshots must remain saved.
    with client.session_transaction() as user_session:
        saved = user_session["demo_logged_plates"]

        assert len(saved) == 2
        assert saved[0]["items"][-1]["name"] == "Boston Cream Parfait"
        assert saved[1]["items"][-1]["name"] == "Brown Rice"


def test_today_closed_hours(monkeypatch):
    """Check that closed dining hours show a friendly message."""
    from unittest.mock import patch

    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test"
    })

    client = app.test_client()

    with client.session_transaction() as user_session:
        user_session["username"] = "teststudent"

    def fake_closed_meal(now=None):
        """Simulate Leo's being closed after dinner."""
        return {
            "meal": "Breakfast",
            "is_open": False,
            "closes_at": None,
            "meals_left": 0,
            "next_meal": None
        }

    monkeypatch.setattr(
        "web_app.routes.today_routes.current_meal",
        fake_closed_meal
    )

    with patch(
        "web_app.routes.today_routes.recommend_plates"
    ) as recommend_mock:
        response = client.get("/today")

    assert response.status_code == 200
    assert b"Leo's is currently closed." in response.data
    assert b"Check back for Breakfast." in response.data
    recommend_mock.assert_not_called()


def test_today_target_uses_logged_meals():
    """Check that logged nutrition reduces the next meal target."""
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test"
    })

    client = app.test_client()

    with client.session_transaction() as user_session:
        user_session["username"] = "teststudent"
        user_session["demo_logged_plates"] = [
            {
                "items": [{"name": "Sample Chicken"}],
                "totals": {
                    "calories": 440,
                    "protein_g": 30,
                    "carbs_g": 50,
                    "fat_g": 14
                }
            }
        ]

    response = client.get("/today")
    page = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "<h3>880</h3>" in page
    assert "<h3>60g</h3>" in page
    assert "<h3>100g</h3>" in page
    assert "<h3>28g</h3>" in page


def test_today_displays_saved_sqlite_meals(tmp_path):
    """Check saved database meals appear on the Today dashboard."""
    from datetime import datetime
    from app.db import init_db, create_user, log_meal
    from app.meal_times import EASTERN

    db_path = str(tmp_path / "saved_meals_test.db")
    init_db(db_path)

    goals = {
        "calories": 2200,
        "protein_g": 150,
        "carbs_g": 250,
        "fat_g": 70
    }

    create_user(
        "savedstudent", goals, "", [], db_path=db_path
    )

    date_str = datetime.now(EASTERN).strftime("%Y-%m-%d")

    log_meal(
        "savedstudent",
        date_str,
        "Lunch",
        [{"name": "Previously Saved Chicken"}],
        {
            "calories": 440,
            "protein_g": 30,
            "carbs_g": 50,
            "fat_g": 14
        },
        db_path=db_path
    )

    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
        "DATABASE_PATH": db_path
    })

    client = app.test_client()

    with client.session_transaction() as user_session:
        user_session["username"] = "savedstudent"

    response = client.get("/today")
    page = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "Previously Saved Chicken" in page
    assert "440 cal /" in page

    # Reloading should not duplicate the saved meal.
    response = client.get("/today")
    page = response.get_data(as_text=True)

    assert page.count("Previously Saved Chicken") == 1


def test_meal_persists_after_logout(tmp_path):
    """Check a logged meal stays saved after logout and login."""
    from datetime import datetime
    from app.db import create_user, get_meals, init_db
    from app.meal_times import EASTERN

    db_path = str(tmp_path / "persistent_meals.db")
    init_db(db_path)

    goals = {
        "calories": 2200,
        "protein_g": 150,
        "carbs_g": 250,
        "fat_g": 70
    }

    create_user(
        "persistentstudent", goals, "", [], db_path=db_path
    )

    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
        "DATABASE_PATH": db_path
    })

    client = app.test_client()

    with client.session_transaction() as user_session:
        user_session["username"] = "persistentstudent"

    # Get a recommendation and log it.
    response = client.get("/today")
    assert response.status_code == 200

    with client.session_transaction() as user_session:
        original_plate = user_session["demo_current_plates"][0]

    response = client.post(
        "/log", data={"plate_index": "0"}
    )
    assert response.status_code == 302

    # Verify the meal was saved to SQLite.
    date_str = datetime.now(EASTERN).strftime("%Y-%m-%d")
    saved = get_meals(
        "persistentstudent", date_str, db_path=db_path
    )

    assert len(saved) == 1
    assert saved[0]["items"] == original_plate["items"]
    assert saved[0]["totals"] == original_plate["totals"]

    # Log out and sign back in.
    client.get("/logout")

    response = client.post(
        "/login",
        data={"username": "persistentstudent"},
        follow_redirects=True
    )

    # The saved meal should still appear.
    assert response.status_code == 200
    assert b"Logged Plate 1" in response.data
    assert len(get_meals(
        "persistentstudent", date_str, db_path=db_path
    )) == 1


def test_today_food_swap():
    """Check swapping a food via POST updates the plate and nutrition."""
    from unittest.mock import patch

    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test"
    })

    client = app.test_client()

    with client.session_transaction() as user_session:
        user_session["username"] = "teststudent"

    # Load and capture the original recommendation.
    response = client.get("/today")
    assert response.status_code == 200

    with client.session_transaction() as user_session:
        original = user_session["demo_current_plates"][0]
        original_calories = original["totals"]["calories"]

    def fake_swap(item, options_df, exclude_names):
        """Return a replacement with 50 additional calories."""
        replacement = dict(item)
        replacement["name"] = "Test Swap Chicken"
        replacement["calories"] = float(item["calories"]) + 50
        return replacement

    # POST the swap, then follow the redirect back to /today.
    with patch(
        "web_app.routes.today_routes.find_swap",
        side_effect=fake_swap
    ):
        response = client.post(
            "/swap",
            data={
                "swap_plate": "0",
                "swap_item": "0",
                "include_treat": "0",
            },
            follow_redirects=True,
        )

    assert response.status_code == 200
    assert b"Food swapped successfully!" in response.data
    assert b"Test Swap Chicken" in response.data

    # Verify the updated plate and nutrition totals were saved.
    with client.session_transaction() as user_session:
        updated = user_session["demo_current_plates"][0]

    assert updated["items"][0]["name"] == "Test Swap Chicken"
    assert updated["totals"]["calories"] == original_calories + 50


def test_multiple_food_swaps_persist():
    """Check a second POST swap does not undo the first."""
    from unittest.mock import patch

    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test"
    })

    client = app.test_client()

    with client.session_transaction() as user_session:
        user_session["username"] = "teststudent"

    def fake_swap(item, options_df, exclude_names):
        """Return a predictable replacement."""
        replacement = dict(item)
        replacement["name"] = "Swapped " + item["name"]
        return replacement

    # The POST route needs recommendations already stored in the session.
    response = client.get("/today")
    assert response.status_code == 200

    with patch(
        "web_app.routes.today_routes.find_swap",
        side_effect=fake_swap
    ):
        # Swap the first food on the first plate.
        response = client.post(
            "/swap",
            data={
                "swap_plate": "0",
                "swap_item": "0",
                "include_treat": "0",
            },
            follow_redirects=True,
        )
        assert response.status_code == 200
        assert b"Food swapped successfully!" in response.data

        with client.session_transaction() as user_session:
            first_name = user_session["demo_current_plates"][0]["items"][0]["name"]

        assert first_name.startswith("Swapped ")

        # Swap a different food on the same plate.
        response = client.post(
            "/swap",
            data={
                "swap_plate": "0",
                "swap_item": "1",
                "include_treat": "0",
            },
            follow_redirects=True,
        )
        assert response.status_code == 200
        assert b"Food swapped successfully!" in response.data

    # The first replacement should still be present after the second swap.
    with client.session_transaction() as user_session:
        items = user_session["demo_current_plates"][0]["items"]

    assert items[0]["name"] == first_name
    assert items[1]["name"].startswith("Swapped ")


def test_edit_profile_updates_existing_user(tmp_path):
    """Check that editing a profile updates SQLite."""
    from app.db import init_db, create_user, get_user

    db_path = str(tmp_path / "edit_profile.db")
    init_db(db_path)

    # Create a student with an existing profile.
    create_user(
        "editingstudent",
        {
            "calories": 2200,
            "protein_g": 150,
            "carbs_g": 250,
            "fat_g": 70
        },
        "vegetarian",
        ["milk"],
        profile={"goal_mode": "manual"},
        db_path=db_path
    )

    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
        "DATABASE_PATH": db_path
    })

    client = app.test_client()

    # Sign in as the existing student.
    with client.session_transaction() as user_session:
        user_session["username"] = "editingstudent"

    # The edit page should load.
    response = client.get("/profile")
    assert response.status_code == 200
    assert b"editingstudent" in response.data

    # Submit updated nutrition goals and preferences.
    response = client.post("/profile", data={
        "username": "editingstudent",
        "goal_mode": "manual",
        "calories": "2000",
        "protein_g": "130",
        "carbs_g": "200",
        "fat_g": "60",
        "diet": "vegan",
        "avoid": ["egg", "soy"]
    })

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/today")

    # Verify the changes were permanently saved.
    updated = get_user("editingstudent", db_path=db_path)

    assert updated["goals"] == {
        "calories": 2000,
        "protein_g": 130,
        "carbs_g": 200,
        "fat_g": 60
    }
    assert updated["diet"] == "vegan"
    assert updated["avoid"] == ["egg", "soy"]
    assert updated["profile"]["goal_mode"] == "manual"
