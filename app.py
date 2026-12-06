"""
Engineering Data Analytics Web Application - AIM-01 Tool Wear Degradation
Computer Programming 1 Final Project, TUP Manila

Continues the Lab 10 Flask app (same models/forms/login structure) and adds:
protected research dashboard, data view, Run Analysis, protected output files,
POST logout with an animated sign-out page. All data work lives in analysis/.
"""
import json
import os
import time
from datetime import datetime
from pathlib import Path

from flask import (Flask, render_template, redirect, url_for, request, flash,
                   abort, send_from_directory)
from flask_login import (LoginManager, login_user, login_required, logout_user,
                         current_user)
from flask_wtf.csrf import CSRFProtect, CSRFError
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash, check_password_hash

try:  # the secret key lives in a local .env file that is never committed
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent / ".env")
except ImportError:
    pass

import pandas as pd

from forms import RegisterForm, LoginForm
from models import db, User
from analysis.pipeline import (run_pipeline, PipelineError, UNIQUE_FILTER,
                               OUT_STATIC, OUT_ANIM, OUT_TABLES, CLEAN_PATH)
from analysis.interpret import build_interpretations

PROJECT_TITLE = ("Statistical Analysis of Tool Wear, Torque, and Rotational Speed "
                 "in a Synthetic Predictive Maintenance Dataset")
TOPIC_ID = "AIM-01"
TOPIC_NAME = "Tool Wear Degradation"
DATASET_NAME = "AI4I 2020 Predictive Maintenance Dataset (synthetic)"

STATIC_GRAPHS = [
    ("graph1_tool_wear_histogram.png", "How is tool wear distributed?"),
    ("graph2_torque_boxplot.png", "Does torque differ between failed and non-failed operations?"),
    ("graph3_torque_vs_speed_scatter.png", "How are torque and rotational speed related?"),
]
ANIMATIONS = [
    ("animation1_cumulative_torque_wear.html",
     "Cumulative reveal: torque vs tool wear",
     "Each frame adds more observations, taken in the dataset's row order. The frame "
     "variable is the number of observations shown. Row order is not a timestamp, so "
     "this is a cumulative reveal, not a time series. Axis scales stay fixed across frames."),
    ("animation2_torque_by_wear_bin.html",
     "Torque distribution across tool-wear ranges",
     "Each frame is one tool-wear range (minutes of wear). Bars count observations in "
     "each torque interval (Nm). The y-axis scale is fixed, so differences in bar height "
     "between frames are real differences in how many observations fall in that range."),
]

app = Flask(__name__, instance_relative_config=True)

# ---- Configuration ---------------------------------------------------------
secret = os.environ.get("SECRET_KEY")
if not secret:
    raise RuntimeError(
        "SECRET_KEY is not set. Copy .env.example to .env and put a long random "
        "value in it (see README). The key is intentionally not stored in the source code.")
os.makedirs(app.instance_path, exist_ok=True)
app.config["SECRET_KEY"] = secret
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + os.path.join(app.instance_path, "app.db")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

csrf = CSRFProtect(app)
db.init_app(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message = "Sign in to open the research dashboard."
login_manager.login_message_category = "info"

with app.app_context():
    db.create_all()  # creates an empty account database on first run


@login_manager.user_loader
def load_user(user_id):
    try:
        return db.session.get(User, int(user_id))
    except (TypeError, ValueError):
        return None


@app.context_processor
def inject_project():
    return {"project_title": PROJECT_TITLE, "topic_id": TOPIC_ID,
            "topic_name": TOPIC_NAME, "dataset_name": DATASET_NAME}


@app.after_request
def no_store_for_signed_in_pages(response):
    # stops the browser's Back button from re-showing protected pages after sign-out
    if current_user.is_authenticated:
        response.headers["Cache-Control"] = "no-store"
    return response


# ---- Public pages ----------------------------------------------------------
@app.route("/")
def home():
    return render_template("home.html")


@app.route("/about")
def about():
    return render_template("about.html", unique_filter=UNIQUE_FILTER["description"])


# ---- Authentication --------------------------------------------------------
@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    form = RegisterForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        user = User(email=email, password=generate_password_hash(form.password.data))
        db.session.add(user)
        try:
            db.session.commit()
        except IntegrityError:  # two sign-ups with the same email at once
            db.session.rollback()
            flash("That email is already registered. Sign in instead.", "error")
            return redirect(url_for("register"))
        flash("Account created. Sign in to open the dashboard.", "success")
        return redirect(url_for("login"))
    return render_template("register.html", form=form)


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    form = LoginForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password, form.password.data):
            login_user(user)
            return redirect(url_for("dashboard"))
        flash("Invalid email or password.", "error")
    return render_template("login.html", form=form)


@app.post("/logout")
def logout():
    logout_user()  # ends the session first, then the confirmation page is shown
    return redirect(url_for("signed_out"))


@app.route("/signed-out")
def signed_out():
    if current_user.is_authenticated:  # opened by URL while still signed in
        return redirect(url_for("dashboard"))
    return render_template("signed_out.html")


# ---- Research helpers ------------------------------------------------------
def _read_json(path):
    try:
        return json.loads(Path(path).read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return None


def load_research_state():
    """Read the cached outputs written by the last pipeline run."""
    results = _read_json(OUT_TABLES / "statistics.json")
    cleaning = _read_json(OUT_TABLES / "cleaning_summary.json")
    run_info = _read_json(OUT_TABLES / "run_info.json")
    ready = bool(results and cleaning)
    return {
        "ready": ready,
        "results": results,
        "cleaning": cleaning,
        "run_info": run_info,
        "interp": build_interpretations(results, cleaning) if ready else None,
        "graphs": [{"file": f, "question": q, "exists": (OUT_STATIC / f).exists()}
                   for f, q in STATIC_GRAPHS],
        "animations": [{"file": f, "title": t, "explain": e, "exists": (OUT_ANIM / f).exists()}
                       for f, t, e in ANIMATIONS],
    }


# ---- Protected research pages ---------------------------------------------
@app.route("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html", **load_research_state())


@app.route("/data")
@login_required
def data_view():
    state = load_research_state()
    preview_html = None
    if CLEAN_PATH.exists():
        try:
            preview = pd.read_csv(CLEAN_PATH, nrows=15)
            preview_html = preview.to_html(classes="data-table", index=False, border=0)
        except (pd.errors.ParserError, pd.errors.EmptyDataError):
            flash("The cleaned data file could not be read. Run the analysis again.", "error")
    return render_template("data.html", preview_html=preview_html,
                           unique_filter=UNIQUE_FILTER["description"], **state)


@app.post("/run-analysis")
@login_required
def run_analysis():
    start = time.perf_counter()
    try:
        out = run_pipeline()
    except PipelineError as exc:  # expected file/column/empty-subset/insufficient-data errors
        flash(f"Analysis could not run: {exc}", "error")
    except Exception:  # anything unexpected: readable message, details in the terminal
        app.logger.exception("Unexpected pipeline failure")
        flash("The analysis stopped because of an unexpected error. "
              "Details were written to the terminal.", "error")
    else:
        elapsed = time.perf_counter() - start
        info = {
            "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "seconds": round(elapsed, 3),
            "rows_analyzed": out["cleaning"]["final_row_count"],
            "scope": "run_pipeline(): load, standardize, filter, clean, analyze, "
                     "3 static graphs, 2 animation files, and export",
        }
        (OUT_TABLES / "run_info.json").write_text(json.dumps(info, indent=2))
        flash(f"Analysis finished in {elapsed:.2f} s on {info['rows_analyzed']} observations.",
              "success")
    return redirect(url_for("dashboard"))


# ---- Protected output files (never served from the public static folder) ----
OUTPUT_DIRS = {"static": OUT_STATIC, "animations": OUT_ANIM, "tables": OUT_TABLES}


@app.get("/outputs/<folder>/<path:filename>")
@login_required
def output_file(folder, filename):
    base = OUTPUT_DIRS.get(folder)
    if base is None:
        abort(404)
    return send_from_directory(base, filename,
                               as_attachment=request.args.get("download") == "1")


@app.get("/download/cleaned-data")
@login_required
def download_cleaned():
    if not CLEAN_PATH.exists():
        flash("There is no cleaned data yet. Run the analysis first.", "error")
        return redirect(url_for("data_view"))
    return send_from_directory(CLEAN_PATH.parent, CLEAN_PATH.name, as_attachment=True)


# ---- Error handling (no raw exception pages) -------------------------------
@app.errorhandler(CSRFError)
def csrf_failed(e):
    flash("Your form expired. Please try again.", "error")
    return redirect(url_for("dashboard" if current_user.is_authenticated else "login"))


@app.errorhandler(404)
def not_found(e):
    return render_template("error.html", code=404, title="Page not found",
                          message="That address does not exist in this application."), 404


@app.errorhandler(405)
def not_allowed(e):
    return render_template("error.html", code=405, title="Action not allowed",
                          message="That page cannot be opened this way. Use the buttons in the app."), 405


@app.errorhandler(500)
def server_error(e):
    return render_template("error.html", code=500, title="Something went wrong",
                          message="The server hit an unexpected problem. "
                                  "Go back and try again."), 500


if __name__ == "__main__":
    app.run(debug=True)
    