# Implementation roadmap

Dates are planning estimates, not approval or delivery commitments. [AGENTS.md](../AGENTS.md) is the requirements baseline.

| Sequence | Work and verification |
|---|---|
| 1. Initialise (Dec 12–14) | Inspect baseline, select a modular monolith, pin dependencies, document decisions and configure SQLite plus optional local PostgreSQL. Use Django tests and Ruff; keep environment files and databases untracked. |
| 2. Foundation (Dec 15–19) | Create the custom user in the initial migration, scoped school/year/grade/class/subject and enrolment models. Seed 6A English-medium demo Mathematics with 40 IDs, an assigned teacher and three terms. Implement session login, scoped dashboards and readonly roster. Verify anonymous, inactive, unassigned, class-only, cross-subject and cross-school access before enabling marks. |
| 3. First marks prototype (start Dec 20–27 milestone early) | Create synthetic activity definitions with independent category/mode and a single criterion. Snapshot eligible subject enrolments. Enter individual scores, record assessment-specific group membership and source scores, save drafts atomically with revision checks, show row errors, render a provisional activity summary and export matching Excel. Audit writes; verify rollback, conflicts, Excel parity and separation of group results. |
| 4. Finish marks workflow | Version approved rubrics and effective dates; support multi-criterion entry, contributions and approved allocation; add submit/review/finalise/reopen only after authority is confirmed. Implement synthetic roster maintenance and scope-tested staff setup. Validate on PostgreSQL with concurrent clients. |
| 5. Summaries (Dec 28–Jan 3) | Reconcile approved subject and term examples before enabling official report cards or results. Add remaining configuration, reports, guides, responsive/bilingual usability checks and accessibility testing. Do not infer missing or exempt policies. |
| 6. Pilot (Jan 4–9) | Class teachers exercise both modes on representative devices; record time, errors and feedback. Verify restoration, operational security, load, permissions and rollback. Confirm real-data, hosting, retention and deferral approvals. |
| 7. Target rollout (Jan 10 onward, unconfirmed) | Only an authorised controlled rollout after release gates. Otherwise deliver a synthetic demonstration. |
| Later | Attendance, parent access, communication, offline, resources, homework tracking, quizzes, timetable, behaviour, assets and rollover follow their own approvals; no migration or UI for these now. |

## First prototype acceptance

- Sign in locally; only assigned scope is shown. Guessing identifiers does not grant access.
- Record a zero separately from missing, absent, exempt and not applicable; reject an invalid batch without losing entered values or writing valid siblings.
- Record group scores separately from student scores; do not allocate group marks to students.
- Catch a stale revision and audit successful mutations; render and export the same provisional values.
- Reproduce the demo from migrations and an idempotent seed. Demonstrate to the product owner once available and collect approval evidence separately.

The prototype now includes the staff dashboard, profile, and synthetic management screens, including same-grade transfers by a principal. Rehearse them with the seeded principal and teachers during the pilot. Production transfer approval, delegated account management, and privacy approvals are still open.
