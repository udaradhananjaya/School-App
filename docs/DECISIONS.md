# Decision log

No school approvals are inferred. Record approvals with authority, date, source and affected rule/version.

## Technical decisions — local prototype only

- **T-01:** Use Django 5.2 LTS, Python 3.13 and Django's test runner. PostgreSQL is the target; SQLite enables setup without Docker. PostgreSQL-specific concurrency and restore verification is a separate gate.
- **T-02:** Use Django templates, CSS and small progressively enhanced scripts first. Keep domain writes in Python services and share scoped reads with versioned JSON endpoints. React/TypeScript/DRF remain proposed options if subsequent clients need them; do not maintain a duplicate UI now.
- **T-03:** Inject one synthetic school, class and subject via an idempotent management command. Demo seeds cannot create official grading policy. Only one synthetic criterion per activity is exposed in this slice.
- **T-04:** Prototype writes require active assignment to the subject offering, even for principals and class teachers. No staff delegation, publishing or review endpoints are enabled.
- **T-05:** No separate paid, cloud, telemetry, CDN or messaging services. Commit/push requires developer direction.
- **T-06:** Prototype management uses the existing school-scoped principal role. Primary class teachers can manage synthetic students in their own class; subject-only teachers keep the minimal offering roster. Protect technical and principal accounts, and do not allow school admins to change the global active flag of an account with access to another school.
- **T-07:** Adapt the MIT-licensed TailAdmin HTML community patterns for the Django shell. Build CSS locally with the locked Tailwind CLI; keep account palettes, Sinhala/English, Django routes and progressive enhancement. No Alpine, React, CDN, or second runtime server is needed.

## School decisions still open

| ID | Required evidence / decision | Blocked work |
|---|---|---|
| D-01 | Blank/anonymised subject sheets and fictitious worked calculations: maxima, weights, competence, missing data, rounding and grade bounds | Official evaluation and reports |
| D-02 | Worked group examples, overlapping membership rules, contribution method | Individual attribution of group marks |
| D-03 | Approved term/subject weights and applicability, positions, ties and support thresholds | Official aggregates and ranking |
| D-04 | School-approved privacy policy resolving contradictory field list, per-role field visibility and minimal roster ID | Any real student record |
| D-05 | Approved school infrastructure, access, backups, budget and legal/policy review | Production and parent access |
| D-06 | Offline necessity, timing, device and sync policy | Offline and MVP deferral approval |
| D-07 | Named approval/reopen/publish, transfer and account delegation rules | Staff write delegation and official workflow |
| D-08 | Guardian identity and links, consent and screenshot/print limitation acceptance | Parent portal |
| D-09 | Approved identity/attempt model without student accounts | Quizzes |
| D-10 | Verified recipients, consent, mechanism and costs | WhatsApp and absence alerts |
| D-11 | Two-year retention start, scope, anonymisation, audit and backups | Production lifecycle |
| D-12 | Other class mediums, subject labels/eligibility, teacher roster, branding and reviewed Sinhala copy | Final configuration |
| D-13 | Exact date, MVP deferrals and promotion/section continuity | Release/rollover |

Request also anonymised report layouts/examples and schedule product-owner verification of the prototype. Keep real records outside this project.
