"""
AnonyFeed — Anonymous, Domain-Verified Student Feedback Portal

Run this with:  python app.py
Then open:      http://127.0.0.1:5000

See README.md for full setup instructions and comments below for anything
you need to fill in or edit before presenting / deploying.
"""

import time
import secrets
from functools import wraps

from flask import (
    Flask, render_template, request, redirect,
    url_for, session, flash, jsonify
)

from config import Config
from models import db, Feedback, Vote, CATEGORY_CHOICES, SEVERITY_CHOICES
from utils import generate_otp, hash_token, send_otp_email, is_allowed_domain

app = Flask(__name__)
app.config.from_object(Config)
db.init_app(app)

class OtpChallenge(db.Model):
    id = db.Column(db.String(64), primary_key=True)
    user_token = db.Column(db.String(64), nullable=False, index=True)
    digest = db.Column(db.String(64), nullable=False)
    expires_at = db.Column(db.Float, nullable=False, index=True)
    attempts = db.Column(db.Integer, nullable=False, default=0)


with app.app_context():
    db.create_all()  # creates anonyfeed.db automatically on first run


@app.context_processor
def inject_token_badge():
    """Makes a short, human-friendly display code (e.g. ANON-7F42) available
    to every template when the visitor is verified — purely cosmetic, it's
    just the first 4 hex characters of their token, uppercased."""
    token = session.get("token")
    display = f"ANON-{token[:4].upper()}" if token else None
    return {"token_badge": display}


# ---------------------------------------------------------------------
# Access-control decorators
# ---------------------------------------------------------------------
def student_required(f):
    """Blocks a route unless this browser session holds a verified token."""
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not session.get("token"):
            flash("Please verify your university email first.", "error")
            return redirect(url_for("verify"))
        return f(*args, **kwargs)
    return wrapper


def admin_required(f):
    """Blocks a route unless this browser session is logged in as admin."""
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not session.get("is_admin"):
            return redirect(url_for("admin_login"))
        return f(*args, **kwargs)
    return wrapper


# ---------------------------------------------------------------------
# Public pages
# ---------------------------------------------------------------------
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/verify", methods=["GET", "POST"])
def verify():
    if request.method == "GET":
        return render_template("verify.html")

    email = request.form.get("email", "").strip()
    if not is_allowed_domain(email):
        flash("Please enter a valid Gmail address.", "error")
        return render_template("verify.html")

    now = time.time()
    user_token = hash_token(email)
    recent = OtpChallenge.query.filter_by(user_token=user_token).filter(
        OtpChallenge.expires_at > now + Config.OTP_EXPIRY_SECONDS - 60
    ).first()
    if recent:
        flash("Please wait one minute before requesting another code.", "error")
        return render_template("verify.html")

    code = generate_otp()
    challenge_id = secrets.token_hex(32)
    if not send_otp_email(email, code):
        flash("Unable to send OTP right now. Please try again.", "error")
        return render_template("verify.html")

    OtpChallenge.query.filter(OtpChallenge.expires_at <= now).delete()
    OtpChallenge.query.filter_by(user_token=user_token).delete()
    db.session.add(OtpChallenge(
        id=challenge_id,
        user_token=user_token,
        digest=hash_token(f"otp:{challenge_id}:{code}"),
        expires_at=time.time() + Config.OTP_EXPIRY_SECONDS,
    ))
    db.session.commit()
    for key in ("pending_email", "pending_otp", "otp_expiry", "otp_attempts"):
        session.pop(key, None)
    session["otp_challenge_id"] = challenge_id
    flash("A 6-digit verification code has been sent to your Gmail address.", "success")
    return redirect(url_for("otp"))


@app.route("/otp", methods=["GET", "POST"])
def otp():
    challenge_id = session.get("otp_challenge_id")
    if not challenge_id:
        return redirect(url_for("verify"))

    active = OtpChallenge.query.filter(
        OtpChallenge.id == challenge_id,
        OtpChallenge.expires_at > time.time(),
        OtpChallenge.attempts < Config.MAX_OTP_ATTEMPTS,
    )
    challenge = active.first()
    if challenge is None:
        session.pop("otp_challenge_id", None)
        flash("Please request a new verification code.", "error")
        return redirect(url_for("verify"))

    if request.method == "GET":
        return render_template("otp.html")

    entered = request.form.get("otp", "").strip()
    digest = hash_token(f"otp:{challenge_id}:{entered}")
    token = challenge.user_token
    if active.filter_by(digest=digest).delete(synchronize_session=False):
        db.session.commit()
        session.pop("otp_challenge_id", None)
        session["token"] = token
        flash("Verified! You're now browsing anonymously.", "success")
        return redirect(url_for("submit"))

    active.update(
        {OtpChallenge.attempts: OtpChallenge.attempts + 1},
        synchronize_session=False,
    )
    db.session.commit()
    if active.first() is None:
        session.pop("otp_challenge_id", None)
        flash("Please request a new verification code.", "error")
        return redirect(url_for("verify"))

    flash("Incorrect code. Please try again.", "error")
    return render_template("otp.html")


@app.route("/submit", methods=["GET", "POST"])
@student_required
def submit():
    """Step 3: verified (anonymous) student writes feedback."""
    valid_categories = [c[0] for c in CATEGORY_CHOICES]
    valid_severities = [s[0] for s in SEVERITY_CHOICES]

    if request.method == "POST":
        category = request.form.get("category", "")
        title = request.form.get("title", "").strip()
        location = request.form.get("location", "").strip()
        severity = request.form.get("severity", "medium")
        content = request.form.get("content", "").strip()
        consent = request.form.get("consent")

        errors = []
        if category not in valid_categories:
            errors.append("Please choose a target department/domain.")
        if not title:
            errors.append("Please add a short issue summary.")
        if severity not in valid_severities:
            severity = "medium"
        if len(content) < 10:
            errors.append("Please write a bit more detail in the narrative (at least 10 characters).")
        if not consent:
            errors.append("Please confirm the anonymity checkbox to publish.")

        if errors:
            for e in errors:
                flash(e, "error")
            return render_template(
                "submit.html", categories=CATEGORY_CHOICES, severities=SEVERITY_CHOICES,
                form=request.form,
            )

        # Note: this row stores NO token, NO email, NO identifying data —
        # a submission is intentionally untraceable back to any student.
        feedback = Feedback(
            category=category, title=title, location=location,
            severity=severity, content=content,
        )
        db.session.add(feedback)
        db.session.commit()

        flash("Your feedback was submitted anonymously. Thank you.", "success")
        return redirect(url_for("feed"))

    return render_template("submit.html", categories=CATEGORY_CHOICES, severities=SEVERITY_CHOICES, form={})


@app.route("/feed")
def feed():
    """Public feed — anyone can view; voting requires verification."""
    active_category = request.args.get("category", "all")
    items = Feedback.query.order_by(Feedback.created_at.desc()).all()
    if active_category != "all":
        items = [f for f in items if f.category == active_category]

    my_token = session.get("token")
    my_votes = {}
    if my_token:
        for v in Vote.query.filter_by(token_hash=my_token).all():
            my_votes[v.feedback_id] = v.vote_type

    all_items = Feedback.query.all()
    total_count = len(all_items)
    resolved_count = sum(1 for f in all_items if f.status == "resolved")
    total_votes = sum(len(f.votes) for f in all_items)

    return render_template(
        "feed.html",
        items=items,
        categories=CATEGORY_CHOICES,
        active_category=active_category,
        my_votes=my_votes,
        is_verified=bool(my_token),
        total_count=total_count,
        resolved_count=resolved_count,
        total_votes=total_votes,
    )


@app.route("/vote/<int:feedback_id>/<vote_type>", methods=["POST"])
@student_required
def vote(feedback_id, vote_type):
    """AJAX endpoint: verified students vote yes/no on whether an issue is genuine."""
    if vote_type not in ("yes", "no"):
        return jsonify({"error": "invalid vote type"}), 400

    token = session["token"]
    existing = Vote.query.filter_by(feedback_id=feedback_id, token_hash=token).first()
    if existing:
        existing.vote_type = vote_type
    else:
        db.session.add(Vote(feedback_id=feedback_id, token_hash=token, vote_type=vote_type))
    db.session.commit()

    fb = Feedback.query.get_or_404(feedback_id)
    return jsonify({"yes": fb.yes_votes, "no": fb.no_votes})


# ---------------------------------------------------------------------
# Admin
# ---------------------------------------------------------------------
@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        # FILL ME: set ADMIN_USERNAME / ADMIN_PASSWORD in your .env file
        if username == Config.ADMIN_USERNAME and password == Config.ADMIN_PASSWORD:
            session["is_admin"] = True
            session["admin_username"] = username
            return redirect(url_for("admin_dashboard"))
        flash("Incorrect username or password.", "error")
    return render_template("admin_login.html")


@app.route("/admin/logout")
def admin_logout():
    session.pop("is_admin", None)
    return redirect(url_for("index"))


@app.route("/admin/dashboard")
@admin_required
def admin_dashboard():
    items = Feedback.query.order_by(Feedback.created_at.desc()).all()
    open_count = sum(1 for f in items if f.status == "open")
    return render_template(
        "admin_dashboard.html",
        items=items,
        categories=CATEGORY_CHOICES,
        open_count=open_count,
        total_count=len(items),
    )


@app.route("/admin/resolve/<int:feedback_id>", methods=["POST"])
@admin_required
def admin_resolve(feedback_id):
    fb = Feedback.query.get_or_404(feedback_id)
    fb.status = "resolved" if fb.status == "open" else "open"
    db.session.commit()
    return redirect(url_for("admin_dashboard"))


if __name__ == "__main__":
    # debug=True is fine for local demo/presentation. Turn it OFF
    # (debug=False) before deploying anywhere public.
    app.run(debug=False)
