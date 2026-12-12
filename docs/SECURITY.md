# Security and deployment boundaries

The prototype runs on loopback for synthetic use only. Do not expose Django's development server or load real records.

- Django password hashes, server-side sessions, HttpOnly session cookies, CSRF enforcement and authenticated no-store responses. No public signup, API token, parent access or admin UI.
- Deny by default. Scope reads by assigned offering, assigned class or principal school role. Only a subject-assigned actor may mutate marks. Validate posted row keys against the assessment snapshot. Never use Django's superuser flag as an academic permission.
- Record actor, timestamp, scope and changed draft values in audit events. No profile data or credentials in audit payloads.
- School principals can create unprivileged accounts and maintain scoped assignments; they cannot edit principal or technical accounts, grant elevated roles, or deactivate a cross-school account globally. Staff edit only their own profile and password. Only principals and assigned primary class teachers can manage a class roster in this synthetic prototype.
- Before deployment: approved privacy/retention/hosting and review permissions, environment-owned secrets, HTTPS and secure cookie settings, login throttling, operational access review, PostgreSQL concurrency verification, production settings, approved backup/restore, and staff acceptance. No automated deletion or publication is implemented.
