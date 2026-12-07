"""
Database models.

Notice what is NOT here: there is no student / user / email table anywhere
in this file. The database only ever stores the feedback content itself
and an anonymous, one-way token used purely to stop double-voting.
"""

from datetime import datetime
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

# Feel free to edit this list — (key, icon) — to match categories that
# make sense for your organization / department. The icon is just an
# emoji shown on the category tile in the submit form.
CATEGORY_CHOICES = [
    ("Infrastructure", "\U0001F3D7\uFE0F"),
    ("Academics", "\U0001F393"),
    ("Hostel & Mess", "\U0001F6CF\uFE0F"),
    ("Faculty Conduct", "\U0001F5E3\uFE0F"),
    ("Transport", "\U0001F68C"),
    ("Examinations", "\U0001F4DD"),
]

SEVERITY_CHOICES = [
    ("low", "Low (Quality of Life)"),
    ("medium", "Medium (Impacts Study)"),
    ("high", "High (Safety / Critical)"),
]


class Feedback(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    category = db.Column(db.String(50), nullable=False)
    title = db.Column(db.String(120), nullable=False, default="")
    location = db.Column(db.String(120), nullable=False, default="")
    severity = db.Column(db.String(10), nullable=False, default="medium")
    content = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), default="open")  # "open" or "resolved"
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    votes = db.relationship("Vote", backref="feedback", cascade="all, delete-orphan")

    @property
    def yes_votes(self):
        return sum(1 for v in self.votes if v.vote_type == "yes")

    @property
    def no_votes(self):
        return sum(1 for v in self.votes if v.vote_type == "no")


class Vote(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    feedback_id = db.Column(db.Integer, db.ForeignKey("feedback.id"), nullable=False)

    # token_hash is a one-way HMAC hash (see utils.hash_token). It can never
    # be reversed back into an email address. It exists ONLY so the same
    # anonymous student can't vote twice on the same feedback item.
    token_hash = db.Column(db.String(64), nullable=False)
    vote_type = db.Column(db.String(3), nullable=False)  # "yes" or "no"
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    __table_args__ = (
        db.UniqueConstraint("feedback_id", "token_hash", name="one_vote_per_token"),
    )
