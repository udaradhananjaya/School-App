# Grade 6 School Assessment

Local development prototype for Sri Lankan Grade 6 marks entry. Use **synthetic data only**. See the [roadmap](docs/ROADMAP.md), [decision log](docs/DECISIONS.md), [database and API notes](docs/DATABASE.md), [assessment boundaries](docs/ASSESSMENT_RULES.md) and [security notes](docs/SECURITY.md).

The modular Django backend uses server-rendered templates and local static assets in the first slice. No separate frontend server is required. PostgreSQL is the target; SQLite is the zero-service development path.

## Run locally (PowerShell)

From the project root, with Python 3.13:

```powershell
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r backend/requirements-dev.lock
.venv/Scripts/python.exe backend/manage.py migrate
.venv/Scripts/python.exe backend/manage.py seed_demo
.venv/Scripts/python.exe backend/manage.py runserver 127.0.0.1:8000 --insecure
```

Open <http://127.0.0.1:8000/>. The seed command prompts for a password on first creation; subsequent runs preserve the password and existing marks. Use login ID `demo-teacher`.

### Try the management workspace

```powershell
.venv/Scripts/python.exe backend/manage.py migrate
.venv/Scripts/python.exe backend/manage.py seed_demo --with-admin
```

Choose a password for the local `demo-admin` account when prompted. It is a principal for the synthetic school, not a Django superuser. Sign in with it to manage classes and offerings, bilingual subject names, synthetic enrolments, and staff accounts. To let `demo-teacher` manage the synthetic 6A roster, set its primary class assignment in **Users**; its existing subject assignment already permits marks entry.

Use the profile badge to edit your own names or change your password. The theme follows the device initially. Choosing the opposite theme persists for this browser; **Use system theme** removes that override.

1. Open **6A → Mathematics → Demo: Individual exercise**. Enter scores (including zero), or choose a non-scored status. Enter moves to the next score; Shift+Enter moves back. Save the draft and compare the provisional activity summary with its Excel export.
2. Open **Demo: Group exercise**, enter a group name and save. Open **Group membership**, assign at least one synthetic student, then enter and save a group score. Group scores do not become individual marks.
3. Use the language control to switch between English and Sinhala. Activity names and criteria entered by staff are stored as entered.

The local server enables development static files with `--insecure` on loopback only. It generates a new session-signing secret on restart unless a local `DJANGO_SECRET_KEY` is configured in the shell, so restarting may require signing in again.

## Checks

```powershell
.venv/Scripts/python.exe backend/manage.py test tests
.venv/Scripts/python.exe backend/manage.py check
.venv/Scripts/python.exe backend/manage.py makemigrations --check --dry-run
.venv/Scripts/python.exe -m ruff check .
.venv/Scripts/python.exe -m ruff format --check .
node --check frontend/static/marks.js
```

There is no JS bundle or production build in this slice. The test runner uses a separate database. On macOS/Linux use `.venv/bin/python`.

To rebuild the compiled Sinhala catalogue after editing it:

```powershell
.venv/Scripts/pybabel.exe compile -D django -d frontend/locales -l si
```

To repeat the optional browser smoke test using installed Microsoft Edge:

```powershell
.venv/Scripts/python.exe -m pip install -r frontend/tests/requirements.lock
.venv/Scripts/python.exe frontend/tests/smoke.py
```

The smoke test uses a temporary database and password. Set `SCHOOL_TEST_BROWSER=chrome` in your shell to use installed Chrome.

## Optional PostgreSQL

With Docker Compose installed, set a locally generated `DB_PASSWORD` in your shell, then run `docker compose up -d db`. Set `DB_NAME=school_demo`, `DB_USER=school_demo`, `DB_HOST=127.0.0.1` and optionally `DB_PORT=5432` in that same shell before running the Django commands. With PostgreSQL, use a local development account allowed to create a separate test database, and never point these commands at a school database.
