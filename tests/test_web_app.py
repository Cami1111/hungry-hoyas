import pytest

from web_app import create_app


def test_homepage_loads():
    """Check that the app starts and serves the homepage."""
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test-only-key",
    })

    response = app.test_client().get("/")

    assert response.status_code == 200
    assert b"HungryHoyas" in response.data


#using pytest.raises to check missing configuration.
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



def test_profile_submission():
    """Check that the profile form accepts a submission."""
    from web_app import create_app

    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test"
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
            "fat_g": "70"
        },
        follow_redirects=True
    )

    assert response.status_code == 200
    assert b"Form received!" in response.data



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
    assert b"No balanced plates match the sample Lunch menu" in response.data



def test_demo_login():
    """Check valid and invalid demo usernames."""
    from web_app import create_app

    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test"
    })

    client = app.test_client()

    # An unknown username should be rejected.
    response = client.post(
        "/login",
        data={"username": "unknown"},
        follow_redirects=True
    )

    assert response.status_code == 200
    assert b"Demo mode: please enter teststudent." in response.data

    # The correct demo username should create a session.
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
    assert b"Plate added to your demo meal log!" in response.data
    assert b"Logged Plate 1" in response.data

    # Check that the selection was stored in the session.
    with client.session_transaction() as user_session:
        assert user_session["logged_plate_indices"] == [0]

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
