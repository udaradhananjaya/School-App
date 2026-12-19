# AGENTS.md — School Management System

## 1. Agent mandate

This file is the initial requirements baseline and persistent coding-agent instruction for this repository. Read it before planning or changing code. The product owner is the school teacher (developer's wife); the developer owns technical implementation; school leadership approves academic rules, permissions and deployment. Requirements below distinguish confirmed needs from proposed implementation choices and unresolved decisions. Do not treat proposed choices as school-approved policy.

- Inspect the repository before changing it. Preserve existing working code and conventions. If empty, initialise the architecture below.
- Implement small, tested vertical slices. Start with one class and one subject; generalise through configuration, not duplicated code.
- Do not invent syllabus rules, grades, weights, ranking rules or privacy permissions. Use explicitly labelled synthetic fixtures until approved rules are supplied.
- Never upload real student data, credentials, database dumps or school documents to GitHub, AI tools, third-party services or external infrastructure without explicit school authorisation. Use synthetic data in development, tests and demos.
- Keep scope limited to the approved release. Do not implement deferred features merely because they appear in this file.
- Maintain `docs/DECISIONS.md`, `docs/ROADMAP.md`, `docs/DATABASE.md`, `docs/ASSESSMENT_RULES.md`, `docs/SECURITY.md`, `CHANGELOG.md` and `README.md` as implementation proceeds. Record unresolved requirements and assumptions; update this file only when requirements change with owner approval.
- Before finishing a task, run relevant tests, lint, type checks, migration checks and builds. Report actual results, changed files, assumptions and blockers. Never claim a test passed if not run.
- Ask for approval before irreversible data operations, production deployment, external services, paid dependencies or changes to approved academic rules. Do not commit or push without developer direction.

## 2. Product context and confirmed requirements

Build a responsive school web application for Sri Lankan Grade 6 new-syllabus marks management, replacing paper-based recording and manual evaluation. The priority is fast individual and group activity marks entry, accurate student evaluation and term summaries. The initial school has classes 6A, 6B, 6C, 6D, approximately 40 students each (160 total). At least 14 teachers work with each class; the unique teacher count is unknown because teachers may teach multiple classes. Each class has a dedicated class teacher. 6A is English medium; other class mediums are not confirmed. Support English and Sinhala UI, school branding, phones, tablets and computers, and users with moderate technical ability. Support limited connectivity eventually. Design for other grades without enabling them initially.

Initial subject catalogue (school-supplied labels; confirm official names and abbreviations): Mathematics, Science, Sinhala, Buddhism, Catholicism, Tamil, English, Geography, Civics, TFL, Aquatic, ICT, Aesthetic, PTS. Do not assume all students take every subject; religious subjects and other options may be mutually exclusive. Model actual subject enrolments.

Three terms per academic year. Preserve prior-year records subject to the two-year retention policy. Annual summaries combine three terms using an approved average rule. Automatic advancement is requested; class assignments should not change arbitrarily each year. Future whole-school support is required. Do not promote into an unconfigured grade or overwrite historical enrolment.

School administration approval is reported. No allocated hosting budget. Internal school use, with authenticated parent access eventually. Restrictions on off-school storage apply; exact policy is unresolved. Target: second week of January 2027 (planning target 10 January; confirm exact date). Baseline date: 12 December 2026. Class teachers maintain daily data and conduct acceptance testing. Success is time saved and ease of use.

## 3. Release scope and functional requirements

### MVP — January 2027 (proposed scope)

| ID | Requirement | Acceptance intent |
|---|---|---|
| FR-01 | Authentication, user roles and class/subject assignments | Only authorised users can access assigned data; no public registration |
| FR-02 | Academic years, three terms, grades, classes, mediums, subjects and subject enrolments | Four classes configurable; no hardcoded assumptions in business logic |
| FR-03 | Student profiles, search, registration, class transfers and withdrawals | Maintain historical enrolment; restrict confidential fields; see privacy blocker |
| FR-04 | Assessment definitions and criteria | Support formative/summative independently of individual/group; configurable maximum marks, criteria, weights and rules |
| FR-05 | Individual activity marks | Bulk editable class grid, keyboard navigation, validation, save drafts and clear save status |
| FR-06 | Group activity marks | Assessment-specific group membership, group scores and optional individual contribution scores; approved allocation method |
| FR-07 | Evaluation engine | Deterministic totals, averages, grades, class positions and support flags using approved rules only |
| FR-08 | Marks review and corrections | Draft, submitted, reviewed, finalised; authorised reopen with reason; audit all changes |
| FR-09 | Summaries and analytics | Student, subject, class and grade views; completion, averages, trends, term and annual summaries |
| FR-10 | Individual report cards and Excel exports | Staff-only exports, match on-screen approved results, no prescribed report layout |
| FR-11 | Staff dashboard and bilingual responsive UI | Class list on login, principal class lists and marks sheets; accessible on phone and desktop |
| FR-12 | Security, audit and backups | Server-side object-level access checks, traceability, tested restoration and school-approved hosting |

Class positions and support thresholds are requested but must remain unavailable until rules are approved. Report cards must identify incomplete or provisional results. Staff-facing print/PDF is optional and not required for MVP. Parent portal and offline marks entry are confirmed broader requirements but proposed for later releases; obtain approval for that deferral before production rollout. If offline entry is essential for January, reprioritise rather than silently omit it.

### Subsequent releases — confirmed features, proposed order

| ID | Module | Scope |
|---|---|---|
| FR-13 | Attendance | Daily present/absent, absence reason, parent absence notification, term-end attendance summary and charts; distinguish unrecorded from absent |
| FR-14 | Parent portal | Own child's published marks, class information and announcements; verified parent-child links; no student accounts; no other students' data |
| FR-15 | Communication | Class-specific teacher announcements, parent acknowledgement of important notices, parent meetings and WhatsApp contact with teachers |
| FR-16 | Offline | Approved offline class data/marks entry, reliable sync, conflict detection and clear pending status; exact scope unresolved |
| FR-17 | Homework tracking | Track incomplete homework assigned outside app; no online homework assignment/submission workflow |
| FR-18 | Learning resources | PDF, worksheets, notes, videos or links with class/subject permissions and approved storage |
| FR-19 | Quizzes | Online MCQs and automatic marking; identity/attempt workflow unresolved because students have no accounts |
| FR-20 | Timetable/calendar | Class timetables, school events, holidays, meetings and reminders; principal edits schedules |
| FR-21 | Behaviour | Disciplinary incidents, private teacher observations, rewards/points; never visible to parents or students |
| FR-22 | Textbooks | Distribution records by student, subject and year; optional return tracking |
| FR-23 | Inventory | Classroom equipment, quantities, condition and assignment |
| FR-24 | Annual rollover | Approved automatic advancement, historical records, retention enforcement and eventual whole-school expansion |

Explicitly excluded: student login accounts, student photos, homework assignment/submission online, individual teacher timetables, examination schedules, achievement/award certificates, extracurricular/sports tracking, payments/contributions, teacher duty tracking and unrelated administrative automation. No in-app messaging requirement: WhatsApp is the requested communication channel. Start with staff-initiated click-to-chat only if approved; automatic absence alerts require an approved delivery mechanism. Do not claim manual links are automatic notifications. Avoid sensitive data in message URLs or templates; obtain consent and verify recipients. Automated WhatsApp integration may cost money and transmit data externally.

## 4. Roles and authorisation

One person may hold multiple roles (e.g. class teacher and subject teacher). Authorisation must combine role, school, academic year, class, subject, enrolment and parent-child relationship. Deny by default; enforce in API querysets, service operations, exports and object-level permissions, not only UI.

| Capability | Principal | Class teacher | Subject teacher | Parent (later) |
|---|---|---|---|---|
| Academic/class/subject setup | Manage | Read assigned | Read assigned | No |
| Student roster | School-wide | Assigned class | Minimal assigned roster | Own child only |
| Confidential student profile | Authorised | Assigned class | No | Explicitly approved own-child fields only |
| Student registration/transfer/withdrawal | Manage/oversee | Assigned; transfer approval as needed | No | No |
| Assessment criteria approval | Approve (proposed) | Propose/review if delegated | Propose if delegated | No |
| Enter marks | Only explicitly authorised | Only if also assigned subject or delegated | Assigned class + subject | No |
| View marks | School-wide | Assigned class | Assigned subject + class | Published own-child only |
| Finalise/reopen marks | Authorised approval | Review assigned class; approval if delegated | Submit; edit drafts | No |
| Reports/Excel | Authorised school scope | Assigned class | Assigned subject/class | View permitted own-child results; no export |
| Daily attendance | Oversee | Assigned class | No by default | Own child if approved |
| Users/assignments | Manage | Limited delegated class accounts; no privilege escalation | No | No |
| Announcements/resources | Manage | Assigned class | Assigned class/subject as applicable | Read/acknowledge permitted notices |
| Timetable/calendar | Manage | Read | Read | Permitted class data |
| Private observations/rewards | Authorised | Assigned class | Assigned scope if approved | Never |

Technical administrator is a proposed operational role for configuration, deployment and backups, not blanket business-data access. Separate operational and academic privileges; document unavoidable infrastructure access and audit it. Principal and class teachers are confirmed user-account managers. Exact delegation and reviewer permissions need approval. No shared accounts. Prevent self-escalation and cross-class/subject/child access, including guessed UUIDs and bulk endpoints.

## 5. Assessment domain and workflows

Model assessment category (`formative`, `summative`) separately from delivery mode (`individual`, `group`). An assessment belongs to a term, class subject offering and responsible teacher. Support rubric criteria/components, numeric scores and approved competency descriptors. Keep rule versions immutable after use; amendments create new versions and controlled recalculation. Do not execute arbitrary user-supplied code/formulas.

Individual flow: select year/term/class/subject/activity -> load eligible roster -> enter scores in bulk -> validate -> save draft -> submit -> review -> finalise. Use decimals; ensure scores are within approved bounds. Distinguish scored zero, missing, absent, exempt and not applicable. Missing is never automatically zero. Save errors should identify affected rows without losing other edits; define transaction semantics explicitly. Show completion counts and pending saves.

Group flow: create groups for the specific assessment -> select eligible participating students -> record group criterion scores -> optionally enter individual contributions -> apply approved attribution rule -> review per-student derived results -> finalise. Preserve historical membership snapshots. Do not retroactively change marks when a later group changes. Support one group per student per assessment by default only as a provisional rule; confirm whether overlapping groups are allowed. Never assume equal group marks or contribution weights without approval. Store group source marks and individual marks separately, and avoid double counting in derived results.

Calculation engine: pure, deterministic service with unit tests. Direct percentage = obtained / maximum × 100 (maximum must be positive). Weighted result = sum(normalised percentage × weight fraction), with approved weight coverage and missing-data handling. Annual equal average = (T1 + T2 + T3)/3 only if confirmed. Preserve precision until approved rounding stage. Grades, competency levels, ranking/ties, support thresholds, subject applicability, exemptions and incomplete terms require approved rules. No official report or ranking may be generated using guessed criteria. Synthetic example only: individual 40%, group 30%, summative 30%; not school policy.

Review state machine (proposed): draft -> submitted -> reviewed -> finalised; rejection returns to draft with reason. Reopening requires authorised actor, reason and audit event. Published parent results are separate from finalisation. Preserve report version, calculation rule version and source revision for reproducibility. Raw assessment marks are the source of truth; derived summaries can be computed or cached with invalidation. Published snapshots may be retained under the approved policy.

## 6. Database design — proposed PostgreSQL schema

Use Django migrations, UUID primary keys, UTC timezone-aware timestamps, Decimal/Numeric scores (e.g. numeric(12,4), refine based on approved rules), foreign keys, unique constraints and appropriate indexes. Scope all data to school and academic context via validated relationships. Avoid redundant year/class IDs where derivable, or enforce consistency if stored. Use transactions and optimistic revision checks for concurrent edits. Do not cascade-delete historical results accidentally.

### Core tables (MVP)

| Table | Key fields / relationships / constraints |
|---|---|
| schools | id, name, branding settings, timezone (Asia/Colombo) |
| academic_years | school_id, label, start_date, end_date, status; unique school/year |
| terms | academic_year_id, number 1..3, start/end, status; unique year/number |
| grades | school_id, level, label; unique school/level |
| teaching_mediums | code, name_en, name_si; configurable |
| classes | academic_year_id, grade_id, section, medium_id; unique year/grade/section |
| subjects | school_id, code, name_en, name_si, active; unique school/code |
| class_subjects | class_id, subject_id, medium_id; unique offering within class |
| users | Custom Django user from first migration; login ID, password hash, status; no public signup |
| roles / user_roles | Role code; user_id, school_id, role; unique assignment |
| teachers | user_id, school_id, display_name |
| class_teacher_assignments | teacher_id, class_id, effective dates; one active primary class teacher unless approved otherwise |
| teacher_assignments | teacher_id, class_subject_id, effective dates; unique active assignment |
| students | school_id, internal UUID, approved display identifier, status; confidential identity fields only after privacy approval |
| student_private_profiles | student_id unique, approved name/index number/birth date/address fields; separate restricted access; school-scoped unique index number if collected |
| student_contacts | student_id, approved guardian/contact fields; restricted; do not populate until approved |
| student_enrolments | student_id, class_id, start/end dates, status; prevent overlapping active enrolment in same year |
| student_subject_enrolments | enrolment_id, class_subject_id, effective dates; ensure same class and eligible subject |
| assessment_rule_sets | school_id, subject_id, grade_id, version, effective scope, status, approved_by, approved_at; immutable approved versions |
| assessment_criteria | rule_set_id, code, labels, max_score, descriptor configuration, weight, ordering |
| assessments | class_subject_id, term_id, teacher_id, rule_set_id, title, category, mode, max_marks, weight if approved, status, revision |
| assessment_components | assessment_id, criterion_id (optional for simple assessments), title, max_score, weight, ordering |
| assessment_participants | assessment_id, enrolment_id, eligibility/status; unique assessment/enrolment; snapshot roster |
| student_marks | participant_id, component_id, score nullable, status, remarks, entered_by, updated_by, revision; unique participant/component |
| student_groups | assessment_id, name/code; unique assessment/group code |
| group_members | group_id, participant_id, participation status; unique group/participant; enforce same assessment |
| group_marks | group_id, component_id, score nullable, status, entered_by, revision; unique group/component |
| mark_approvals | assessment_id, actor_id, from_state, to_state, reason, timestamp, revision |
| report_snapshots | enrolment/class scope, term/year, rule versions, source revision, result payload, publication status; optional for approved final reports |
| audit_logs | school_id, actor_id, action, entity_type/id, redacted before/after values, reason, request_id, timestamp; append-only to normal users |
| system_settings | school_id, approved configuration key/value; no credentials |

Use explicit score status constraints: scored requires a valid numeric score; absent/missing/exempt/not applicable must not masquerade as zero. Validate cross-table maximums, group membership, component/assessment consistency and enrolment eligibility in transactional domain services (and DB constraints where feasible). Index class/year, subject offerings, assessment term, roster, marks, audit entity and effective assignments. Use revision fields and return conflict responses rather than last-write-wins. For exports, escape formula-like spreadsheet text to prevent spreadsheet injection.

### Later tables (design now, migrate only when needed)

- `parents`, `parent_students` (verified linkage, effective dates, consent); `school_days`, `attendance_records` (unique enrolment/day, status, reason, actor); `attendance_reasons` if needed.
- `announcements`, `announcement_recipients`, `announcement_acknowledgements` (unique notice/user), `notifications`, `notification_delivery_attempts`, `parent_meetings`.
- `homework_records`, `homework_completion`, `learning_resources`; `quizzes`, `quiz_questions`, `quiz_options`, `quiz_attempts`, `quiz_answers` (identity policy pending).
- `behaviour_records`, `reward_points` (restricted, separate from marks); `events`, `timetable_entries` (class, day, period, subject, effective dates).
- `textbooks`, `textbook_distribution`, `inventory_items`, `inventory_transactions`.
- `sync_operations` (client operation UUID, idempotency, revision, actor, outcome) for offline support.

## 7. Implemented architecture and future options

Maintain the modular Django monolith. The prototype uses Python 3.13, Django 5.2 LTS, same-origin session authentication and CSRF, Django templates with progressively enhanced JavaScript, English/Sinhala gettext catalogues, OpenPyXL, SQLite for local development, and PostgreSQL as the production database target. React/TypeScript, a dedicated API client, and a PWA are future options, not prerequisites or parallel stacks. Keep dependencies locked and use the Django test runner, Ruff and the Playwright smoke test. Use the public GitHub repository only for explicitly authorised code and synthetic fixtures; it is not an app deployment and must never hold school records, credentials or database files.

Key repository locations:

```text
AGENTS.md
README.md
CHANGELOG.md
.env.example
.gitignore
compose.yaml
backend/
  manage.py
  config/
  apps/
    accounts/
    academics/
    students/
    assessments/
    reports/
    audit/
    workspace/
  tests/
frontend/
  templates/
  static/
  locales/
  tests/
docs/
  DECISIONS.md
  ROADMAP.md
  DATABASE.md
  ASSESSMENT_RULES.md
  SECURITY.md
```

Follow the [README](README.md) for setup and verification. The normal dev server is loopback-only. Opt in to a specific LAN IPv4 using `SCHOOL_LAN_IP` for synthetic phone testing on a trusted network; LAN testing is not approved production access. Docker Compose is optional for local PostgreSQL; do not assume the PostgreSQL path has been verified just because SQLite tests pass. Never commit `.env`, backups, uploads or real records. Keep domain writes in transactional services and calculations on the backend. Use the existing scoped `/api/v1/` read contracts and CSRF-protected HTML forms; document new API contracts as they are built in [DATABASE.md](docs/DATABASE.md). Do not introduce external runtime services without approval.

Reusable conventions: keep static links content-versioned so an updated template cannot load a cached old stylesheet or script. Reuse the shared directory filter and sortable header templates, and the same scope on counts, searches, exports and object routes. Compile the Sinhala catalogue when changing translated messages.

## 8. UI and usability

Teacher landing page is assigned class list with quick access to marks and pending assessments. Principal landing page shows class lists and marks sheets. Parent portal eventually displays own child's results, class information and announcements. Desktop sidebar, mobile-friendly navigation, accessible labels, keyboard focus, readable Sinhala Unicode fonts and translation catalogues; no hardcoded UI strings. School logo/colours configurable once supplied. English default is proposed, not confirmed.

Marks entry is the primary experience: minimise clicks, bulk grid for ~40 students, tab/enter navigation, clear maximum marks and criterion labels, progress counts, visible validation errors, unsaved-change warning, safe retry and explicit save/sync status. Group entry should show roster, membership and individual derived results. Provide filters by year, term, class, subject and activity. Show data completeness before totals/ranks. Reports: individual student report card, subject class sheet, class summary, grade overview, three-term comparison and annual summary. Use accessible charts for attendance and performance; tables remain available. Never expose peer marks or class-wide rankings to parents.

## 9. Security, privacy, retention and deployment gates

**Critical contradiction:** questionnaire requests name, index number, birth date, home address and contact details, then lists the same fields as information that should not be collected/displayed. Do not resolve this by assumption. Build with synthetic identifiers; do not collect actual confidential fields until the school confirms precisely what may be collected, who may see each field and why. Class teachers and principal are the stated authorised users of confidential information; subject teachers need a minimal roster identifier, which must be approved.

**Hosting gate:** school restrictions on external storage are confirmed but details unknown. Default to local development with synthetic records; proposed production is school-controlled infrastructure with HTTPS and secure remote access only if authorised. Do not deploy real records to free cloud databases, external backups, analytics, CDNs that receive sensitive data or messaging providers without approval. Parent access from home may require network infrastructure, firewall configuration, domain/TLS and ongoing costs. Free software does not guarantee free secure hosting. No public unauthenticated portal. Confirm school device/server availability, internet, backup capacity, remote-access policy and applicable Sri Lankan data-protection obligations before production.

**Screenshot/printing gate:** browsers cannot reliably prevent screenshots, screen photography or all printing. Hide parent print/download controls, deny export APIs, apply print CSS and a privacy-safe visible watermark if approved. Explain limitations; do not promise absolute prevention. Parent views should minimise sensitive data and use no-store caching.

**Retention:** two years requested; confirm start date, scope, archival/deletion rules and backups/audit handling. Do not retain indefinitely by calling it archival; do not auto-delete before approved policy. Implement auditable deletion/anonymisation and backup expiry when authorised. Preserve prior years only within permitted retention.

Security baseline: HTTPS, secure HttpOnly/SameSite cookies, CSRF, password hashing, login throttling, least privilege, staff MFA where feasible, verified parent linkage and account recovery, explicit CORS rules if needed, security headers, input validation, safe file uploads, no public storage, encrypted backups, restoration drills, no PII in URLs/logs/telemetry, redacted audit data and protected access to audit history. Audit marks, attendance, student changes, approval and access/permission changes; log actor and timestamp. Avoid copying sensitive identity fields into generic audit payloads. Restrict exports to authorised scopes. Test horizontal and vertical privilege escalation.

Offline (later unless reprioritised): cache app shell without personal data by default. Only school-approved devices may cache explicitly authorised roster/marks. Use minimal records, bounded expiry, local purge on logout and clear pending status. Browser storage is not a secure vault; remote revocation cannot guarantee deletion while offline. Confirm threat model and device policy. Sync via idempotent operation IDs, server-side reauthorisation, revision checks and explicit conflict resolution; never silently overwrite. No offline finalisation. Do not promise complete offline operation or offline parent access without approval.

### Home-server pilot workflow

The home server is a separate deployment for synthetic data only. This workflow does not authorise production hosting or the transfer of real school records.

1. **Develop locally.** Use a separate development checkout, database and environment. Run the relevant tests, build and migration checks, then commit and push only authorised code and synthetic fixtures to GitHub. Never copy the development database, environment files or credentials into Git or onto the pilot as part of an update.
2. **Run the pilot independently.** Use the [pilot Compose stack](compose.pilot.yaml) for private HTTPS Tailscale Serve and the [LAN overlay](compose.pilot-lan.yaml) for trusted home network access. Both app instances share one persistent PostgreSQL database. Keep secrets and backups outside the release directories. Do not use Funnel or router port forwarding. Keep Django sign-in and object permissions enabled on both routes, and restrict Tailscale access to named testers.
3. **Deploy deliberately.** Pushing to `main` does not deploy. Promote a tested commit to GitHub's `pilot` branch; Jarvis polls it every five minutes, runs verification, backs up the database before schema changes, and checks both HTTPS routes. Keep the previous release available; reverting code alone does not undo database migrations. Verify backup restoration before relying on it for rollback. Follow the [pilot runbook](docs/PILOT.md) for operations and failure recovery; confirm sign-in, scoped access and synthetic writes after workflow changes.
4. **Keep production separate.** Obtain explicit school approval for home hosting and remote access before storing real records. The hosting, privacy, backup and retention gates above still apply.

## 10. Implementation roadmap — proposed, not delivery guarantee

| Dates | Milestone | Exit gate |
|---|---|---|
| Dec 12–14, 2026 | Confirm assessment documents, privacy and MVP; initialise repo/docs | Blockers documented; synthetic development allowed |
| Dec 15–19 | Foundation: authentication, academic setup, assignments, student enrolment | Permission tests and seed dataset pass |
| Dec 20–27 | Individual/group marks, rubric rules, review, audit | One-class/one-subject prototype approved; calculations independently verified |
| Dec 28–Jan 3, 2027 | Summaries, reports, Excel, bilingual responsive UI | Reports reconcile with approved examples |
| Jan 4–9 | Class-teacher pilot, concurrency/security tests, restoration and bug fixes | Product owner accepts; production privacy/hosting gates met |
| Jan 10 onward | Controlled MVP rollout if approved | No critical defects, trained staff, backup/rollback plan |
| Feb 2027 (proposed) | Attendance, parent portal, notifications | Parent verification and hosting approvals |
| Mar 2027 (proposed) | Offline sync, quizzes, resources | Device policy and quiz identity decisions |
| Apr–May 2027 (proposed) | Timetable, calendar, behaviour, rewards, communication | Role-specific acceptance |
| Later | Textbooks, inventory, annual rollover, whole-school expansion | Approved requirements and capacity |

Do not rush production with real student data merely to meet a date. If criteria/hosting/privacy approval is delayed, deliver a synthetic-data prototype and report blockers. Dates are planning estimates, not promises.

## 11. Testing and definition of done

- Unit tests: direct/weighted calculations, decimal precision, rounding, missing vs zero, absent/exempt, incomplete terms, non-applicable subjects, group allocation and no double counting; grades/ranks only after rules approved.
- Integration tests: role/scope checks for every sensitive endpoint; teacher with multiple roles; cross-class and cross-subject access denial; transfer history; group snapshots; duplicate marks rejection; finalised lock/reopen; audit; transaction rollback; concurrent update conflicts; exports reconcile and resist formula injection.
- End-to-end: class teacher registers synthetic students, principal assigns teacher, teacher enters individual and group activity marks for 40 students, submits, reviewer finalises, authorised staff view/export summary. Test Sinhala and English and mobile/desktop; keyboard navigation and accessibility.
- Later tests: parent cannot access unrelated child or private observations, quiz identity, attendance denominator, notification consent/retry, offline idempotency/revocation/conflict, rollover/retention.
- Proposed performance targets on representative infrastructure: class list ~2 seconds, class summary ~5 seconds; load test realistic concurrent teachers (unique count unknown). Measure bulk-entry time with class teachers against paper baseline. No guaranteed speed without measurement.
- Release gate: approved assessment examples match independently calculated results; no critical security defects; backup restore tested; staff user acceptance recorded; production configuration reviewed; rollback plan available.
- Task done: tests/lint/typecheck/build relevant to change pass, migration reviewed, no secrets/PII, docs and changelog updated, report actual command outcomes and remaining risks.

## 12. Unresolved decisions — do not guess

| ID | Decision | Blocking effect |
|---|---|---|
| D-01 | Official new-syllabus assessment sheets per subject: rubrics, activities, weights, maximums, descriptors, rounding, grade boundaries, missing/absence rules | Official calculation and final report release |
| D-02 | Group membership rules, group mark allocation and individual contributions | Final group evaluation |
| D-03 | Annual term weighting, subject weighting, class position/ties, support thresholds and optional subjects | Official summaries/ranks |
| D-04 | Confidential fields collection/display contradiction; minimal subject teacher roster; parent field permissions | Real student data collection |
| D-05 | School-controlled hosting, external storage restriction, home parent access, budget, backup and legal/policy review | Production deployment |
| D-06 | Offline scope and timing, approved devices, local storage and sync policy | Offline data feature and MVP scope approval |
| D-07 | Mark review/finalisation/publishing authority, user management delegation and transfer approval | Production permissions/workflow |
| D-08 | Parent login/verification, multiple guardians/children, screenshot/printing limitation acceptance | Parent portal |
| D-09 | Quiz participation without student accounts; teacher-supervised or another approved approach | Quizzes |
| D-10 | WhatsApp consent, absence notification method and potential costs | Notifications |
| D-11 | Two-year retention scope, deletion timing, backups and audit retention | Production data lifecycle |
| D-12 | Other class mediums, subject abbreviations, subject eligibility, teacher roster, school branding and translations | Final setup |
| D-13 | Exact January deadline, approved MVP deferrals, annual promotion/section continuity | Release and rollover planning |

Request blank/anonymised official assessment sheets, sample completed calculations using fictitious students, school-approved privacy policy and report examples. Record approvals in `docs/DECISIONS.md` and rules in `docs/ASSESSMENT_RULES.md`. Until then, use clearly marked demo rules only and keep unresolved production operations disabled.

## 13. Implementation status and remaining work

The first synthetic-data vertical slice is built. The statuses below describe the current working tree, not a school approval, GitHub release, or deployment. See the [changelog](CHANGELOG.md) for individual changes and the [roadmap](docs/ROADMAP.md) for sequencing. Keep this matrix current when a feature materially changes.

| Requirement | Built in the prototype | Still needed |
|---|---|---|
| FR-01 Staff access | Session login; school-scoped principals, class teachers and subject teachers; staff directory and scoped assignments. Self-service profile/password, first-sign-in profile prompt, optional forced temporary-password change. Principals can remove eligible unused accounts or archive accounts with history. | Approved delegation and provisioning/recovery process. Technical superusers must not bypass school permissions; do not allow a principal to remove a protected or cross-school account. |
| FR-02 Academic setup | Year, term, grade, medium, class, subject, offering and enrolment models; sortable school-scoped class and subject management. Repeatable seed for 6A Mathematics, 40 fictitious students and three terms. | Academic-year, term, grade and medium setup UI; validate configuration for all four classes and their actual subjects, mediums and staff. Do not hardcode configuration or infer D-12. |
| FR-03 Student management | Search, filters, registration with class selection, subject enrolments, withdrawal, and principal-only transfer between sections in the same school, grade and year. Transfer links the old and new enrolments, carries only shared active subjects and leaves historical marks where they were earned. | Approved identity and contact fields, approved roster identifier, dated enrolment/assignment lifecycle, broader historical overlap safeguards, and approved transfer authority. Do not enable real student records until D-04 is resolved. |
| FR-04 Assessments | Formative/summative is independent of individual/group. Synthetic title, one criterion and a configurable decimal maximum; roster snapshot. | Multi-criterion rubrics, competency descriptors, weights, immutable rule versions and approved examples (D-01). |
| FR-05 Individual marks | Editable draft grid, keyboard navigation, mobile numeric keypad and Next score, explicit mark statuses, row errors, unsaved-change feedback, atomic draft saves and revision conflicts. | The draft-entry slice is built; verify with class teachers on representative devices and extend it to approved multi-criterion activities and review (FR-04/FR-08). |
| FR-06 Group marks | Assessment-specific membership and independent group marks; bulk assignment, select all and random balancing among editable groups. Scored membership is locked. Random assignment is a draft convenience, not a policy or a grade calculation. | Approved group membership, corrections, contributions and per-student attribution. Never copy a group score onto student results by assumption (D-02). |
| FR-07 Evaluation | Deterministic decimal direct percentages and a clearly labelled provisional activity mean. Zero is distinct from every non-scored status. | Approved weighted evaluation, missing/exempt and applicability handling, rounding, grades, ranks/ties and support flags (D-01–D-03). |
| FR-08 Review | Revision-checked drafts and change audits only. | Submit, review, reject with reason, finalise, authorised reopen and approval history. Publishing is separate and blocked by approval rules (D-07). |
| FR-09 Summaries | Activity-level completion, saved scores and provisional mean. | Student/subject/class/grade rollups, trends, term and annual summaries, including term completeness and comparable approved results. |
| FR-10 Reports and exports | Scoped activity XLSX matching the provisional screen; spreadsheet text is escaped as literal cells. | Individual report cards, official class marks sheets, approved term/annual exports and reproducible final snapshots. Do not present provisional data as final. |
| FR-11 Staff UI | Responsive sidebar, personalised dashboard, bilingual prototype UI, account-level system/light/dark theme and ten selectable accents. | School branding, Sinhala review and formal accessibility/usability checks; filters, progress and report navigation for the expanded MVP. |
| FR-12 Security and operations | Server-side scope checks, CSRF, protected audit records and a searchable, filtered principal-only activity log. Authenticated server requests are logged alongside business events. | Production HTTPS/session settings, login throttling, recovery and feasible MFA, PostgreSQL concurrency/load checks, encrypted backup restoration, retention and rollback, and accepted pilot/hosting (D-04/D-05/D-11). |

Preserve audit boundaries when adding routes: record named server-side requests and outcomes, not raw paths/query values, bodies, credentials or client-only interactions. Keep domain audits linked to successful transactions. Only school principals can view the admin log for their own schools; unscoped events and unidentified failed sign-ins are not shown there. Do not imply the request log is tamper-proof or that its retention has been approved. Staff contact fields are still synthetic-only, private to the owner and the authorised single-school principal detail view; do not add them to directories, exports or audit payloads.

**Later releases not built (FR-13–FR-24):** attendance and absence alerts; parent portal; communication, acknowledgements, meetings and WhatsApp; offline entry/sync; homework tracking; learning resources; quizzes; timetable/calendar; behaviour/rewards; textbooks; inventory; and annual rollover/retention automation. Retain the exclusions in §3. Do not pull later modules into the January MVP without reprioritisation and approval.

**Next priority:** demonstrate the prototype to the product owner and collect blank/anonymised assessment sheets, worked fictional examples and approval authorities. Finish activity rubrics and the review lifecycle in a narrow slice, then build summaries and exports against approved examples. Before rollout, verify PostgreSQL concurrency and restoration, accessibility, the class-teacher pilot, privacy, hosting and retention; confirm the exact release date and any deferrals. D-01–D-13 remain open unless recorded as approved in the [decision log](docs/DECISIONS.md).
