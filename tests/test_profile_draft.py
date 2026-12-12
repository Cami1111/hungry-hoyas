
"""Check Profile Setup UI and feet/inches calculations."""

from app.db import get_user, init_db
from app.macros import calculate_goals
from web_app import create_app


def test_profile_draft_has_expected_fields():
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
    })

    response = app.test_client().get("/profile")

    assert response.status_code == 200
    assert b"Set up your profile" in response.data
    assert b"Don't use your NetID" in response.data
    assert b'name="height_ft"' in response.data
    assert b'name="height_inches"' in response.data
    assert b"Estimated daily goals" in response.data
    assert b"Save my profile" in response.data


def test_estimated_macros_use_python_calculator():
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
    })

    response = app.test_client().get(
        "/profile/estimate",
        query_string={
            "age": 20,
            "sex": "female",
            "height_in": 66,
            "weight_lb": 140,
            "activity": "moderate",
            "goal": "maintain",
        },
    )

    assert response.status_code == 200

    expected = calculate_goals(
        age=20,
        sex="female",
        height_in=66,
        weight_lb=140,
        activity="moderate",
        goal="maintain",
    )

    assert response.get_json() == expected


def test_profile_saves_height_in_feet_and_inches(tmp_path):
    db_path = str(tmp_path / "profile_feet.db")
    init_db(db_path)

    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
        "DATABASE_PATH": db_path,
    })

    response = app.test_client().post(
        "/profile",
        data={
            "username": "feet_test_student",
            "goal_mode": "calculate",
            "age": "20",
            "sex": "female",
            "height_ft": "5",
            "height_inches": "6",
            "weight_lb": "140",
            "activity": "moderate",
            "goal": "maintain",
            "diet": "vegetarian",
            "avoid": ["milk"],
        },
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/today")

    user = get_user(
        "feet_test_student",
        db_path=db_path,
    )

    assert user["profile"]["height_in"] == 66

    expected = calculate_goals(
        age=20,
        sex="female",
        height_in=66,
        weight_lb=140,
        activity="moderate",
        goal="maintain",
    )

    assert user["goals"] == expected
    assert user["diet"] == "vegetarian"
    assert user["avoid"] == ["milk"]
