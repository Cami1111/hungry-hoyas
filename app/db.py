import json
import sqlite3


"""Saves user profiles and logged meals in SQLite (data/hungry_hoyas.db)."""

DB_PATH = "data/hungry_hoyas.db"

def connect(db_path=DB_PATH):
    """Opens the database and returns the connection."""
    return sqlite3.connect(db_path)


def init_db(db_path=DB_PATH):
    """Creates the users and meal_logs tables if they don't exist."""
    connection = connect(db_path)
    connection.execute("""
        CREATE TABLE IF NOT EXISTS users (
            username TEXT PRIMARY KEY,
            goals TEXT,
            diet TEXT,
            avoid TEXT,
            profile TEXT
        )
    """)
    connection.execute("""
        CREATE TABLE IF NOT EXISTS meal_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT,
            date_str TEXT,
            meal TEXT,
            items TEXT,
            totals TEXT
        )
    """)
    connection.commit()
    connection.close() 


def create_user(username, goals, diet, avoid, profile=None, db_path=DB_PATH):
    """Saves a new user with their goals, diet and foods to avoid."""
    connection = connect(db_path)
    connection.execute(
        "INSERT INTO users (username, goals, diet, avoid, profile) VALUES (?, ?, ?, ?, ?)",
        (username, json.dumps(goals), diet, json.dumps(avoid), json.dumps(profile)),
    )
    connection.commit()
    connection.close()


def get_user(username, db_path=DB_PATH):
    """Returns {"username", "goals", "diet", "avoid", "profile"} or None if not found."""
    connection = connect(db_path)
    row = connection.execute(
        "SELECT username, goals, diet, avoid, profile FROM users WHERE username = ?",
        (username,),
    ).fetchone()
    connection.close()
    if row is None:
        return None
    return {
        "username": row[0],
        "goals": json.loads(row[1]),
        "diet": row[2],
        "avoid": json.loads(row[3]),
        "profile": json.loads(row[4]),
    }


def update_user(username, goals, diet, avoid, profile=None, db_path=DB_PATH):
    """Updates an existing user's goals and preferences."""
    connection = connect(db_path)
    connection.execute(
        "UPDATE users SET goals = ?, diet = ?, avoid = ?, profile = ? WHERE username = ?",
        (json.dumps(goals), diet, json.dumps(avoid), json.dumps(profile), username),
    )
    connection.commit()
    connection.close()

def log_meal(username, date_str, meal, items, totals, db_path=DB_PATH):
    """Saves a plate the user ate for a meal on a date."""
    connection = connect(db_path)
    connection.execute(
        "INSERT INTO meal_logs (username, date_str, meal, items, totals) VALUES (?, ?, ?, ?, ?)",
        (username, date_str, meal, json.dumps(items), json.dumps(totals)),
    )
    connection.commit()
    connection.close()


def get_meals(username, date_str, db_path=DB_PATH):
    """Returns a list like [{"meal", "items", "totals"}, ...] for that day, oldest first."""
    connection = connect(db_path)
    rows = connection.execute(
        "SELECT meal, items, totals FROM meal_logs WHERE username = ? AND date_str = ? ORDER BY id",
        (username, date_str),
    ).fetchall()
    connection.close()
    return [{"meal": row[0], "items": json.loads(row[1]), "totals": json.loads(row[2])}
            for row in rows]


def get_meal_ids(username, date_str, db_path=DB_PATH):
    """Return meal IDs in the same order as get_meals."""
    connection = connect(db_path)

    try:
        rows = connection.execute(
            "SELECT id FROM meal_logs "
            "WHERE username = ? AND date_str = ? ORDER BY id",
            (username, date_str),
        ).fetchall()

        return [row[0] for row in rows]

    finally:
        connection.close()


def delete_logged_meal(username, date_str, log_id, db_path=DB_PATH):
    """Remove only the specified user's meal on the given date."""
    if type(log_id) is not int or log_id <= 0:
        return False

    connection = connect(db_path)

    try:
        cursor = connection.execute(
            "DELETE FROM meal_logs "
            "WHERE id = ? AND username = ? AND date_str = ?",
            (log_id, username, date_str),
        )

        connection.commit()
        return cursor.rowcount == 1

    finally:
        connection.close()
