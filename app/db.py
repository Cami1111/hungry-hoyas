"""Saves user profiles and logged meals in SQLite (data/hungry_hoyas.db)."""

DB_PATH = "data/hungry_hoyas.db"


def init_db(db_path=DB_PATH):
    """Creates the users and meal_logs tables if they don't exist."""
    pass


def create_user(username, goals, diet, avoid, profile=None):
    """Saves a new user with their goals, diet and foods to avoid."""
    pass


def get_user(username):
    """Returns {"username", "goals", "diet", "avoid", ...} or None if not found."""
    pass


def update_user(username, goals, diet, avoid, profile=None):
    """Updates an existing user's goals and preferences."""
    pass


def log_meal(username, date_str, meal, items, totals):
    """Saves a plate the user ate for a meal on a date."""
    pass


def get_meals(username, date_str):
    """Returns a list like [{"meal", "items", "totals"}, ...] for that day."""
    pass
