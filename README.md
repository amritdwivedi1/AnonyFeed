# AnonyFeed

Anonymous, domain-verified student feedback & grievance portal — built for
the MCA Thematic Assessment (SGT University).

Students verify with their official university email, receive an
unlinkable anonymous token, and submit feedback that can never be traced
back to them — while classmates vote on whether an issue is genuine, and
admins triage and resolve without ever seeing who reported what.

---

## 1. Setup

```bash
# 1. Create a virtual environment (recommended)
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Create your environment file
cp .env.example .env
# then open .env and fill in the values marked "FILL ME" —
# see the comments inside .env.example for exact instructions
```

## 2. Run it

```bash
python app.py
```

Open **http://127.0.0.1:5000** in your browser.

> **No SMTP configured yet?** That's fine — the OTP will simply be
> printed in your terminal instead of emailed, so you can test and demo
> the entire flow (verify → OTP → token → submit → vote → admin resolve)
> without setting up email at all. Fill in the `MAIL_*` values in `.env`
> whenever you're ready to send real emails.

## 3. Where to edit things

| What you want to change                         | File to edit                          |
|--------------------------------------------------|----------------------------------------|
| Allowed university email domain(s)                | `.env` → `ALLOWED_EMAIL_DOMAINS` (currently `gmail.com` for testing — switch to your real SGT domain before presenting) |
| Admin username / password                         | `.env` → `ADMIN_USERNAME` / `ADMIN_PASSWORD` (defaults: `amrit1st` / `@Amrit123`) |
| Secret used to hash tokens (keep private!)        | `.env` → `HMAC_PEPPER`                |
| SMTP / real email sending                         | `.env` → `MAIL_*` values              |
| Feedback categories + icons                       | `models.py` → `CATEGORY_CHOICES`      |
| Severity level labels                              | `models.py` → `SEVERITY_CHOICES`      |
| Colors, fonts, layout                             | `static/css/style.css` (top of file has all color variables) |
| Page text / wording                               | `templates/*.html`                    |
| Database (switch SQLite → PostgreSQL)             | `.env` → `DATABASE_URL`               |

Every file also has inline comments marking anything you're expected to
fill in or might want to customize — search for `FILL ME` or `EDIT ME`.

## 4. Project structure

```
anonyfeed_app/
├── app.py                  # Flask routes — the main application logic
├── config.py                # Loads settings from .env
├── models.py                 # Database tables (Feedback, Vote)
├── utils.py                  # OTP generation, email sending, token hashing
├── requirements.txt
├── .env.example               # Copy to .env and fill in your values
├── templates/                 # HTML pages (Jinja2)
│   ├── base.html               # Shared layout, nav, footer
│   ├── index.html               # Landing page
│   ├── verify.html               # Step 1: enter university email
│   ├── otp.html                    # Step 2: enter the 6-digit code
│   ├── submit.html                  # Step 3: write feedback
│   ├── feed.html                     # Public feed + voting
│   ├── admin_login.html               # Admin password gate
│   └── admin_dashboard.html            # Admin view: search, filter, resolve
└── static/
    ├── css/style.css                    # All styling — one design system
    └── js/main.js                        # Voting AJAX, filters, nav toggle
```

## 5. How the anonymity actually works

1. Student enters their university email → checked against
   `ALLOWED_EMAIL_DOMAINS`.
2. A 6-digit OTP is generated and (if SMTP is configured) emailed to
   them. The email + OTP live only in a signed session cookie.
3. On correct OTP entry, the email is converted into a **one-way HMAC-SHA256
   hash** (`utils.hash_token`) using a private `HMAC_PEPPER`, and the raw
   email is immediately deleted from the session. **The email is never
   written to the database or to any log file.**
4. All further actions (submitting feedback, voting) use only this
   token. The token can't be reversed back into an email — it exists
   solely so the same anonymous student can't vote twice on the same
   feedback item.
5. Feedback rows in the database carry **no token, no email, no
   identifying data whatsoever** — a submission is untraceable by design.

### Known limitations (worth mentioning in your presentation / viva)

Being upfront about these shows you understand the system's real
boundaries, not just its happy path:

- **Your SMTP provider's own logs** (e.g. Gmail's servers) will show that
  an email was sent to a given address — that's outside this app's control.
- **Web server access logs** could incidentally capture an email address
  if it appears in a URL or an error trace; this app avoids that by
  keeping the email only in POST body/session, never in a URL.
- **IP-address correlation**: this app does not log IP addresses on
  submission, precisely to avoid timing/IP-based re-identification.
- **Pepper security**: if `HMAC_PEPPER` ever leaks alongside a list of
  student emails, tokens become guessable. Keep it private and never
  commit `.env` to version control.

## 6. Deploying for real

- Set `debug=False` in `app.py` before hosting anywhere public.
- Move off SQLite to PostgreSQL for multi-user reliability
  (`DATABASE_URL=postgresql://user:pass@host:5432/dbname`).
- Put this behind HTTPS always — OTPs and session cookies must never
  travel over plain HTTP.
- Consider a rate limiter (e.g. Flask-Limiter) in front of `/verify` and
  `/otp` to prevent abuse.
