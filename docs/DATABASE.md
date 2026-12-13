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

Prototype assignments and enrolments use active flags; no dated assignment lifecycle is exposed. A principal can transfer a synthetic student between sections in the same school, grade and academic year. The new enrolment links to the inactive source via `previous_enrolment`; active source subjects transfer only when the destination offers the same subject ID. Old subject enrolments, assessment snapshots and marks remain linked to the original class. Transfer does not backfill destination activities or apply term aggregation rules. Class and subject management preserve referenced offerings, and withdrawn students keep their historical assessment snapshot. The `member` school role records school membership for account management and grants no academic access by itself. A group member is a roster participant with an optional assessment-specific group. Once a group is scored, membership is sealed even if its current score is later cleared. Group and student marks are separate tables.

The staff workspace adds HTML routes under `/profile/`, `/classes/`, `/subjects/`, `/students/`, and `/users/`. Management writes are transactional, CSRF-protected, and scoped independently of the navigation. Renaming a subject's bilingual labels does not change its code; changing a class does not move it to another academic year or grade.

The staff user stores optional self-service address, phone number and staff ID fields, plus a profile-setup flag. The migration leaves previously signed-in accounts out of onboarding; staff who have not signed in yet are prompted to review their profile. The flag clears when the owner saves the profile.

A nullable deletion timestamp identifies archived staff accounts. The archive operation removes active assignments and sign-in access without dropping foreign keys to assessments, assignments, or audit actors. Unused staff may be hard-deleted; their removal audit retains only the target UUID and actor, not profile details.

The class directory counts only offerings visible to the signed-in user. Active student counts appear only for principals and class teachers with roster access, and count active class enrolments rather than subject enrolments.

Theme and accent preferences are stored on the signed-in user's account. They default to the device theme and the app's theme-specific accent and can be saved from Settings.

The audit table holds both committed business events and request metadata. Request events include a named route, HTTP method and status, and a scoped target UUID when available. The school and actor may be null for unattributed activity. The principal-only `/audit/` view is read-only and paginated by most recent event.
