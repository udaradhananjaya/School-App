# Changelog

## Unreleased — Phase 1

- Add a pull-based pilot release workflow with preflight tests, migration backups, and checks on both HTTPS routes.
- Add optional LAN HTTPS access to the same synthetic pilot database, without changing Tailscale access.
- Add a separate synthetic-data pilot stack with PostgreSQL, Gunicorn, HTTPS session settings and a Tailscale identity allowlist in front of Django sign-in.
- Establish synthetic-only local development, verification commands and the January MVP decision gates.
- Add session sign-in, scoped class and subject views, UUID academic and enrolment records, and a repeatable 40-student Grade 6A Mathematics seed.
- Add synthetic activity creation, atomic individual and group draft entry, revision conflicts and draft auditing.
- Add English/Sinhala prototype controls, provisional activity summaries and matching Excel exports.
- Add Django integration tests and a browser smoke workflow for both marks modes.
- Add a scoped staff dashboard and navigation, self-service profile and password editing, and a system-aware theme toggle.
- Add school-scoped class, subject, and staff management, plus synthetic student registration, search, subject enrolment and non-destructive withdrawal.
- Anchor desktop navigation to the viewport edge, keep compact navigation above the content on phones, and use red accents in dark mode.
- Version stylesheet and script URLs by content so returning browsers load the updated assets.
- Let principals optionally require new staff to change their temporary password before accessing the app.
- Add a single student registration form with class selection, roster sorting and filters, and principal-only transfers that preserve historical marks and carry shared enrolments.
- Center staff sign-in and combine the subject catalogue and offerings in a searchable, sortable directory.
- Greet staff by first name (or login ID) and prompt new users to review their profile at sign-in.
- Add a sortable, searchable staff directory with scoped profile details and confirmed deletion or history-preserving archival.
- Replace the class list with a sortable directory with filters and permission-scoped counts.
- Display saved marks without unnecessary decimal zeros and provide a Next score control for mobile keyboards.
- Highlight the dashboard welcome and support assigning several students to an editable group in one action.
- Select all eligible group members and randomly distribute selected students across unsealed groups.
- Move theme selection to per-user Settings and add ten selectable accent colors.
- Log application requests and sign-ins and expose a school-scoped, read-only activity log to principals.
- Start the TailAdmin HTML redesign with the shared shell, dashboard, and sign-in, backed by a reproducible local CSS build.
- Show plain-language audit actions, record names and outcomes while keeping the raw diagnostics expandable.
- Rename the app School Management System and use a theme-aware graduation cap logo with a fixed-color favicon.
- Allow principals to change subject codes without disturbing assignments or historical marks.
- Add Sinhala as a selectable teaching medium without changing existing classes.
- Offer a rolling six-year class catalogue and grades 6–13, and store class sections in uppercase.
