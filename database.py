
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash

DATABASE = "scholarmatch.db"


def get_connection():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection


def create_tables():
    connection = get_connection()

    connection.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            education TEXT,
            course TEXT,
            state TEXT,
            percentage REAL,
            income REAL,
            category TEXT
        )
    """)

    connection.commit()
    connection.close()


def register_user(name, email, password, education="", state=""):
    connection = get_connection()

    try:
        hashed_password = generate_password_hash(password)

        connection.execute("""
            INSERT INTO users (name, email, password, education, state)
            VALUES (?, ?, ?, ?, ?)
        """, (name, email, hashed_password, education, state))

        connection.commit()
        return True

    except sqlite3.IntegrityError:
        return False

    finally:
        connection.close()


def login_user(email, password):
    connection = get_connection()

    user = connection.execute(
        "SELECT * FROM users WHERE email = ?",
        (email,)
    ).fetchone()

    connection.close()

    if user and check_password_hash(user["password"], password):
        return user

    return None
