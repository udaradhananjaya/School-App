# School Management System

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

For a larger local test fixture, initialise the demo with `seed_demo --with-admin`, then run:

```powershell
.venv/Scripts/python.exe backend/manage.py seed_test_school
```

This expands the existing synthetic SQLite school to 32 classes (Grades 6–13, sections A–D), with 20–30 active synthetic students per class and 12 subjects. The English/Sinhala class mixes and sample subject schedules are fixtures, not official curriculum rules. Where needed, demo students are transferred between sections without deleting prior enrolments or assessment history. Sign in as `demo-admin` to see the full school; teacher accounts retain their existing access.

### Test on a phone over Wi-Fi

For synthetic data on a trusted LAN only, set the PC's LAN IPv4 in PowerShell and bind Django to that address:

```powershell
$env:SCHOOL_LAN_IP = '192.168.31.253'
.venv/Scripts/python.exe backend/manage.py runserver "${env:SCHOOL_LAN_IP}:8000" --insecure
```

Open <http://192.168.31.253:8000/> on a phone on the same network. Update the example if the PC's address changes. If Windows Firewall blocks the connection, allow inbound TCP 8000 only on the trusted private network and only from the local subnet. Do not use port forwarding. The normal launch remains loopback-only.

### Try the management workspace

```powershell
.venv/Scripts/python.exe backend/manage.py migrate
.venv/Scripts/python.exe backend/manage.py seed_demo --with-admin
```

Choose a password for the local `demo-admin` account when prompted. It is a principal for the synthetic school, not a Django superuser. Sign in with it to manage classes and offerings, bilingual subject names, synthetic enrolments, and staff accounts. To let `demo-teacher` manage the synthetic 6A roster, set its primary class assignment in **Users**; its existing subject assignment already permits marks entry.

If you forgot the local principal password, run `.venv/Scripts/python.exe backend/manage.py changepassword demo-admin`. A Django superuser does not bypass the app's school and teaching assignments.

Use the profile badge to edit your own names or change your password. In **Settings**, choose **Follow device**, **Light**, or **Dark**, and choose a theme default or one of ten accent colors. Save settings to apply your preferences to your account on any device.

1. Open **6A → Mathematics → Demo: Individual exercise**. Enter scores (including zero), or choose a non-scored status. Enter moves to the next score; Shift+Enter moves back. Save the draft and compare the provisional activity summary with its Excel export.
2. Open **Demo: Group exercise**, enter a group name and save. Open **Group membership**, assign at least one synthetic student, then enter and save a group score. Group scores do not become individual marks.
3. Use the language control to switch between English and Sinhala. Activity names and criteria entered by staff are stored as entered.

Use `--insecure` to enable development static files on loopback or the explicitly configured trusted LAN address. The server generates a new session-signing secret on restart unless a local `DJANGO_SECRET_KEY` is configured in the shell, so restarting may require signing in again.

### Rebuild the workspace styles

The shared shell, dashboard and sign-in adapt patterns from the [TailAdmin HTML community edition](https://github.com/TailAdmin/tailadmin-free-tailwind-dashboard-template); see the [MIT notice](frontend/TAILADMIN-LICENSE.txt). The compiled stylesheet is included, so running Django does not require Node or a separate frontend server. When changing Tailwind classes or the CSS source, rebuild locally with Node 22 and npm:

```powershell
Push-Location frontend
npm.cmd ci
npm.cmd run build
Pop-Location
```

The build compiles the selected [Bootstrap 6 alpha](https://getbootstrap.com/docs/6.0/customize/sass/) components and scans the Django templates for the existing Tailwind utilities. Bootstrap styles cards, tables, assignment badges, and primary actions; the School App still controls its layout, themes, and JavaScript. The build omits both frameworks' resets. Both generated stylesheets are served locally by Django with versioned URLs. No CDN, Bootstrap JavaScript bundle, or Node runtime is needed on Jarvis. Keep the generated CSS current when changing the styles or templates.

## Checks

```powershell
.venv/Scripts/python.exe backend/manage.py test tests
.venv/Scripts/python.exe backend/manage.py check
.venv/Scripts/python.exe backend/manage.py makemigrations --check --dry-run
.venv/Scripts/python.exe -m ruff check .
.venv/Scripts/python.exe -m ruff format --check .
node --check frontend/static/marks.js
```

There is no JavaScript bundle. The test runner uses a separate database. On macOS/Linux use `.venv/bin/python` and `npm` instead of `npm.cmd`.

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

## Home-server pilot

The synthetic pilot has two HTTPS entry points: Tailscale and, optionally, the home LAN. They use the same accounts and PostgreSQL database, separate from local development.

Push development work to `main` as usual. That does **not** update Jarvis. To publish the tested GitHub `main` revision to the pilot:

```powershell
git fetch origin main
if ($LASTEXITCODE -eq 0) { git push origin refs/remotes/origin/main:refs/heads/pilot }
```

Jarvis polls `pilot` every five minutes, tests the candidate, backs up PostgreSQL before migrations, and checks both HTTPS routes after switching. See the [pilot runbook](docs/PILOT.md) for setup, logs, staff access, and rollback.
