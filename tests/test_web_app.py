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


# came from ChatGPT: using pytest.raises to check missing configuration.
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

