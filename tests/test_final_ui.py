"""Check final Homepage navigation and closed-meal UI."""

from bs4 import BeautifulSoup

from app.db import create_user, init_db
from web_app import create_app
from web_app.routes import today_routes


def nav_labels(response):
    """Return visible navigation link labels."""
    soup = BeautifulSoup(
        response.get_data(as_text=True),
        "html.parser"
    )

    nav = soup.find("nav", attrs={
        "aria-label": "Main navigation"
    })

    return [
        a.get_text(" ", strip=True)
        for a in nav.find_all("a")
    ]


def test_home_navigation_for_new_visitor():
    """New visitors should see Get Started, not Log Out."""
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
    })

    labels = nav_labels(app.test_client().get("/"))

    assert "Get Started" in labels
    assert "Our Mission" in labels
    assert "Log Out" not in labels


def test_home_navigation_for_signed_in_student():
    """Signed-in students should see their dashboard links."""
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
    })

    client = app.test_client()

    with client.session_transaction() as s:
        s["username"] = "demo_student"

    response = client.get("/")
    labels = nav_labels(response)

    assert "Today" in labels
    assert "My profile" in labels
    assert "Log Out" in labels
    assert "Get Started" not in labels
    assert b"Continue to Today" in response.data


def test_closed_today_hides_inactive_target(
    tmp_path, monkeypatch
):
    """Closed dining hours should not display a Breakfast target."""
    db_path = str(tmp_path / "final_ui.db")
    init_db(db_path)

    create_user(
        "final_ui_student",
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
        "current_meal",
        lambda: {
            "meal": "Breakfast",
            "is_open": False,
            "closes_at": None,
            "meals_left": 0,
            "next_meal": None,
        },
    )

    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
        "DATABASE_PATH": db_path,
    })

    client = app.test_client()

    with client.session_transaction() as s:
        s["username"] = "final_ui_student"

    response = client.get("/today")

    assert response.status_code == 200
    assert b"No active meal target" in response.data
    assert b"Target for Breakfast" not in response.data
    assert b"Your top 3 breakfast plates" not in response.data
    assert b"Add a sweet treat" not in response.data
    assert b"Leo's is currently closed." in response.data
