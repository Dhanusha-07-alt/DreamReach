
from flask import Flask, render_template, request, redirect, url_for, session
from authlib.integrations.flask_client import OAuth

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

app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)

create_tables()

# GOOGLE AND MICROSOFT AUTHENTICATION
oauth = OAuth(app)

GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID")
GOOGLE_CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET")

MICROSOFT_CLIENT_ID = os.environ.get("MICROSOFT_CLIENT_ID")
MICROSOFT_CLIENT_SECRET = os.environ.get("MICROSOFT_CLIENT_SECRET")

if GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET:
    oauth.register(
        name="google",
        client_id=GOOGLE_CLIENT_ID,
        client_secret=GOOGLE_CLIENT_SECRET,
        server_metadata_url=(
            "https://accounts.google.com/.well-known/openid-configuration"
        ),
        client_kwargs={
            "scope": "openid email profile"
        }
    )

if MICROSOFT_CLIENT_ID and MICROSOFT_CLIENT_SECRET:
    oauth.register(
        name="microsoft",
        client_id=MICROSOFT_CLIENT_ID,
        client_secret=MICROSOFT_CLIENT_SECRET,
        server_metadata_url=(
            "https://login.microsoftonline.com/common/v2.0/"
            ".well-known/openid-configuration"
        ),
        client_kwargs={
            "scope": "openid email profile"
        }
    )


# COMMON GOOGLE AND MICROSOFT LOGIN FUNCTION
def complete_oauth_login(name, email):

    if not email:
        return False

    email = email.strip().lower()

    connection = get_connection()

    user = connection.execute(
        "SELECT * FROM users WHERE email = ?",
        (email,)
    ).fetchone()

    connection.close()

    if user is None:

        random_password = secrets.token_urlsafe(32)

        register_user(
            name or email.split("@")[0],
            email,
            random_password
        )

        connection = get_connection()

        user = connection.execute(
            "SELECT * FROM users WHERE email = ?",
            (email,)
        ).fetchone()

        connection.close()

    if user is None:
        return False

    session.clear()
    session["user_id"] = user["id"]

    return True


# PREVENT BROWSER FROM SHOWING OLD LOGGED-IN PAGES
@app.after_request
def prevent_page_caching(response):
    response.headers["Cache-Control"] = (
        "no-store, no-cache, must-revalidate, private"
    )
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

        if not name or not email:
            error = "Please enter your name and email."

        elif len(password) < 8:
            error = "Password must contain at least 8 characters."

        elif password != confirm_password:
            error = "Passwords do not match."

        else:

            success = register_user(name, email, password)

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


# GOOGLE LOGIN
@app.route("/login/google")
def google_login():

    if not GOOGLE_CLIENT_ID or not GOOGLE_CLIENT_SECRET:
        return render_template(
            "login.html",
            error="Google sign-in is not configured yet."
        )

    redirect_uri = url_for(
        "google_callback",
        _external=True
    )

    return oauth.google.authorize_redirect(redirect_uri)


# GOOGLE CALLBACK
@app.route("/auth/google/callback")
def google_callback():

    try:
        token = oauth.google.authorize_access_token()

        user_info = token.get("userinfo")

        if not user_info:
            user_info = oauth.google.userinfo(token=token)

        if not user_info.get("email_verified"):
            return render_template(
                "login.html",
                error="Please use a verified Google email address."
            )

        success = complete_oauth_login(
            user_info.get("name"),
            user_info.get("email")
        )

        if success:
            return redirect(url_for("dashboard"))

        return render_template(
            "login.html",
            error="Google login failed. Please try again."
        )

    except Exception:
        return render_template(
            "login.html",
            error="Google sign-in failed. Please try again."
        )


# MICROSOFT LOGIN
@app.route("/login/microsoft")
def microsoft_login():

    if not MICROSOFT_CLIENT_ID or not MICROSOFT_CLIENT_SECRET:
        return render_template(
            "login.html",
            error="Microsoft sign-in is not configured yet."
        )

    redirect_uri = url_for(
        "microsoft_callback",
        _external=True
    )

    return oauth.microsoft.authorize_redirect(redirect_uri)


# MICROSOFT CALLBACK
@app.route("/auth/microsoft/callback")
def microsoft_callback():

    try:
        token = oauth.microsoft.authorize_access_token()

        user_info = token.get("userinfo")

        if not user_info:
            user_info = oauth.microsoft.userinfo(token=token)

        email = (
            user_info.get("email")
            or user_info.get("preferred_username")
        )

        success = complete_oauth_login(
            user_info.get("name"),
            email
        )

        if success:
            return redirect(url_for("dashboard"))

        return render_template(
            "login.html",
            error="Microsoft login failed. Please try again."
        )

    except Exception:
        return render_template(
            "login.html",
            error="Microsoft sign-in failed. Please try again."
        )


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
                raise ValueError(
                    "Please complete all required fields."
                )

            if not 0 <= percentage <= 100:
                raise ValueError(
                    "Percentage must be between 0 and 100."
                )

            if income < 0:
                raise ValueError(
                    "Income cannot be negative."
                )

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
            error = (
                "Something went wrong. Please check your details."
            )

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
    response.headers["Cache-Control"] = (
        "no-store, no-cache, must-revalidate, private"
    )

    return response


# RUN APPLICATION
if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 5000)),
        debug=False
    )
