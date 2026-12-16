# Campus Lost & Found

A university lost-and-found platform. Students register with an index number, report lost
or found belongings, browse predefined containers, search real reports, claim ownership,
and message each other privately.

Stack: HTML5, CSS3, JavaScript, Python Flask, SQLite, SQLAlchemy and Flask-SocketIO.

## Run the application

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open <http://127.0.0.1:5055>. Set `CAMPUS_PORT` to use another port. On macOS, port
5000 is often used by AirPlay Receiver, which is why the app uses 5055.

The database is created at `instance/campus.db` on first start. The nine containers and
63 item types are seeded automatically. **No student accounts or reports are created.**
Every counter starts at zero and is computed from the database.

## Create an administrator

Administrators use the same login page but get an administration dashboard. Create the
first one from the command line:

```bash
source .venv/bin/activate
export ADMIN_INDEX="ADMIN/001"
export ADMIN_NAME="Student Services"
export ADMIN_PASSWORD="a-long-password"
flask --app app create-admin
```

The command creates the account if it does not exist, or resets its password. Additional
administrators are promoted from **Administration → Students**.

## Main routes

| Area | Route |
| --- | --- |
| Home | `/` |
| Containers | `/containers`, `/containers/<slug>` |
| Lost / found lists | `/lost`, `/found` |
| Search | `/search?q=...` |
| Report | `/report/<id>` |
| New report | `/reports/new/lost`, `/reports/new/found` |
| Messages | `/messages` |
| Dashboard | `/dashboard` |
| Profile | `/profile` |
| Administration | `/admin` |

## Data model

Separate tables with foreign keys: `students`, `administrators`, `categories`,
`item_types`, `reports`, `conversations`, `messages`, `claims`, `notifications`,
`abuse_reports`, `blocks`, `password_resets`, `match_suggestions`.

Reports use `status` (`open`, `recovered`, `removed`) and a soft moderation state. A report
is never marked recovered automatically; a student or administrator confirms it.

## Security and privacy

- Passwords are hashed with PBKDF2-SHA256 (600,000 iterations).
- CSRF tokens protect every state-changing request, including Socket.IO actions via the session.
- All database access uses SQLAlchemy parameters, not string-built SQL.
- Jinja autoescaping and a strict Content-Security-Policy protect against XSS.
- Uploads are limited to JPG, PNG and WebP, 5 MB, and the file signature is checked.
- Login, registration, password reset, reports, claims, messages and moderation have rate limits.
- Sessions are HttpOnly and SameSite=Lax. Set `COOKIE_SECURE=1` when you serve over HTTPS.
- Students can only open conversations they belong to. Blocking stops messages both ways.
- Health, insurance, bank and student ID reports hide details and photos from other students.
  Card-like numbers are redacted before storage. Identifying information is private.
- Telephone, WhatsApp and email are never shown on public profiles.
- Administrators can review reported listings and accounts, suspend users, remove listings
  and resolve ownership claims.

## Password reset

Email delivery is not configured. The reset page creates a single-use link that expires in
one hour and shows it to the person who made the request. Connect an email service before
using the platform with real students in production.

## Automatic matching

When a report is saved, the system compares it with open reports of the opposite type in
the same container. It scores the title, description, location and date, stores a
`match_suggestion`, and notifies both students. A match is only a suggestion; the students
must confirm ownership themselves.

## Production notes

- Serve through a real WSGI server with Flask-SocketIO support (for example gunicorn with
  eventlet) or a reverse proxy that supports WebSockets.
- Set `SECRET_KEY`, `DATABASE_URL` and `COOKIE_SECURE=1`.
- Back up `instance/campus.db` and `instance/uploads/`.
- The built-in server is for development only.
