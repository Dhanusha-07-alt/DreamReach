
from flask import Flask, render_template, request, redirect, url_for, session
from data_cleaning import load_scholarships
from recommendation import recommend_scholarships
from database import (
    create_tables,
    register_user,
    login_user as verify_login,
    get_connection
)
import secrets
import os

app = Flask(__name__)
app.secret_key = secrets.token_hex(32)

create_tables()


# PREVENT BROWSER FROM SHOWING OLD LOGGED-IN PAGES
@app.after_request
def prevent_page_caching(response):
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, private"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response


# HOME PAGE
@app.route("/")
def home():
    return render_template("index.html")


# REGISTER PAGE
@app.route("/register", methods=["GET", "POST"])
def register():

    error = None

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        # NEW: Get education level and state
        education = request.form.get("education_level", "")
        state = request.form.get("state", "")

        if not name or not email:
            error = "Please enter your name and email."

        elif not education or not state:
            error = "Please select your education level and state."

        elif len(password) < 8:
            error = "Password must contain at least 8 characters."

        elif password != confirm_password:
            error = "Passwords do not match."

        else:
            # NEW: Save education and state in database
            success = register_user(
                name,
                email,
                password,
                education=education,
                state=state
            )

            if success:
                return redirect(url_for("login"))

            error = "This email is already registered."

    return render_template("register.html", error=error)


# LOGIN PAGE
@app.route("/login", methods=["GET", "POST"])
def login():

    error = None

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = verify_login(email, password)

        if user:
            session.clear()
            session["user_id"] = user["id"]
            return redirect(url_for("dashboard"))

        error = "Incorrect email or password."

    return render_template("login.html", error=error)


# STUDENT DASHBOARD
@app.route("/dashboard")
def dashboard():

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = get_connection()

    user = connection.execute(
        "SELECT * FROM users WHERE id = ?",
        (session["user_id"],)
    ).fetchone()

    connection.close()

    if user is None:
        session.clear()
        return redirect(url_for("login"))

    return render_template("dashboard.html", user=user)


# STUDENT PROFILE
@app.route("/profile", methods=["GET", "POST"])
def profile():

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = get_connection()

    user = connection.execute(
        "SELECT * FROM users WHERE id = ?",
        (session["user_id"],)
    ).fetchone()

    if user is None:
        connection.close()
        session.clear()
        return redirect(url_for("login"))

    error = None

    if request.method == "POST":

        try:
            name = request.form.get("name", "").strip()
            education = request.form.get("education", "")
            course = request.form.get("course", "")
            state = request.form.get("state", "")
            percentage = float(request.form.get("percentage", ""))
            income = float(request.form.get("income", ""))
            category = request.form.get("category", "")

            if not name or not course or not education or not state:
                raise ValueError("Please complete all required fields.")

            if not 0 <= percentage <= 100:
                raise ValueError("Percentage must be between 0 and 100.")

            if income < 0:
                raise ValueError("Income cannot be negative.")

            connection.execute("""
                UPDATE users
                SET name = ?,
                    education = ?,
                    course = ?,
                    state = ?,
                    percentage = ?,
                    income = ?,
                    category = ?
                WHERE id = ?
            """, (
                name,
                education,
                course,
                state,
                percentage,
                income,
                category,
                session["user_id"]
            ))

            connection.commit()
            connection.close()

            return redirect(url_for("dashboard"))

        except ValueError as e:
            error = str(e)

        except Exception:
            error = "Something went wrong. Please check your details."

    connection.close()

    return render_template(
        "profile.html",
        user=user,
        error=error
    )


# FIND SCHOLARSHIPS
@app.route("/scholarships")
def scholarships():

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = get_connection()

    user = connection.execute(
        "SELECT * FROM users WHERE id = ?",
        (session["user_id"],)
    ).fetchone()

    connection.close()

    if user is None:
        session.clear()
        return redirect(url_for("login"))

    if (
        user["education"] is None
        or user["percentage"] is None
        or user["income"] is None
        or user["state"] is None
    ):
        return redirect(url_for("profile"))

    student = {
        "education": user["education"],
        "percentage": user["percentage"],
        "income": user["income"],
        "state": user["state"]
    }

    all_scholarships = load_scholarships()

    results = recommend_scholarships(
        student,
        all_scholarships
    )

    return render_template(
        "scholarships.html",
        results=results
    )


# LOGOUT PAGE
@app.route("/logout")
def logout():

    session.clear()

    response = redirect(url_for("home"))
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, private"

    return response


# RUN APPLICATION
if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 5000)),
        debug=False
    )
