# Database and contracts

Use UUIDs in school-domain records, protected relationships for history, UTC storage and Colombo display. SQLite is not the PostgreSQL concurrency/restore gate. See [requirements baseline](../AGENTS.md) for target schema; tables outside this prototype are not materialised.

- Foundation models: school, academic year, term, grade, teaching medium, school class, subject, offering, school role, class and subject assignment, synthetic student, class enrolment and subject enrolment.
- Assessment prototype: assessment with one maximum/criterion, snapshot participant rows, student marks, groups and group marks, and append-oriented audit events. Snapshot and mark updates are service-owned. PostgreSQL row locks and compare-and-swap revisions protect writes; a posted draft is atomic.
- Tenant boundaries are based on school relationships, not on a client-supplied school ID. No private profile or contact tables are present.
- Add versioned rule sets, multi-criterion marks, non-overlapping historical enrolments, report snapshots and authorised lifecycle services as subsequent slices, not inferred policy.

## Actual Phase 1 endpoints

| Method and path | Response / access |
|---|---|
| GET `/api/v1/me/` | Session account ID and login ID. |
| GET `/api/v1/classes/` | Scoped classes that have visible subject offerings; includes offering IDs. |
| GET `/api/v1/class-subjects/{offering_id}/roster/` | Eligible synthetic enrolment IDs and display IDs only. |
| GET `/offerings/{offering_id}/` | Scoped subject and activity list with current eligible roster. |
| GET/POST `/offerings/{offering_id}/new/` | CSRF-protected activity definition; subject assignment required. Snapshots the eligible roster at creation. |
| GET/POST `/assessments/{assessment_id}/` | Scoped detail and activity summary; subject assignment required to submit the CSRF-protected draft form. |
| GET `/assessments/{assessment_id}/export/` | Staff-scoped synthetic XLSX with the same scores, statuses and displayed aggregates. |

JSON reads return `401 authentication_required` without a session and `404 not_found` for inaccessible objects. HTML writes return `422` with submitted field values on validation failure and `409` for revision conflicts. Successful writes redirect; a no-op does not add a revision or audit event. Draft writes use forms, not a public JSON mutation contract.

Prototype assignments and enrolments use active flags; no transfer or dated assignment lifecycle is exposed. Class and subject management preserve referenced offerings, and withdrawn students keep their historical assessment snapshot. The `member` school role records school membership for account management and grants no academic access by itself. A group member is a roster participant with an optional assessment-specific group. Once a group is scored, membership is sealed even if its current score is later cleared. Group and student marks are separate tables.

The staff workspace adds HTML routes under `/profile/`, `/classes/`, `/subjects/`, `/students/`, and `/users/`. Management writes are transactional, CSRF-protected, and scoped independently of the navigation. Renaming a subject's bilingual labels does not change its code; changing a class does not move it to another academic year or grade.
