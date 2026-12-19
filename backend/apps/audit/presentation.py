import json
from collections import defaultdict
from uuid import UUID

from django.db.models import F
from django.utils.translation import get_language, ngettext
from django.utils.translation import gettext_lazy as _

from apps.academics.models import Offering, SchoolClass, Subject
from apps.assessments.models import Assessment
from apps.students.models import Enrolment
from apps.workspace.services import school_staff

PAGE_NAMES = {
    "dashboard": _("Dashboard"),
    "classes": _("Class directory"),
    "class-detail": _("Class details"),
    "class-create": _("New class"),
    "class-edit": _("Class editor"),
    "subjects": _("Subject directory"),
    "subject-create": _("New subject"),
    "subject-edit": _("Subject editor"),
    "offering": _("Class subject"),
    "students": _("Student directory"),
    "student-add": _("Student registration"),
    "student-create": _("Student registration"),
    "student-edit": _("Student enrolment"),
    "student-transfer": _("Student transfer"),
    "users": _("Staff directory"),
    "user-create": _("New staff account"),
    "user-detail": _("Staff profile"),
    "user-edit": _("Staff access"),
    "user-delete": _("Staff account removal"),
    "profile": _("Your profile"),
    "preferences": _("Settings"),
    "password_change": _("Password change"),
    "password_change_done": _("Password change confirmation"),
    "assessment": _("Activity marks"),
    "assessment-create": _("New activity"),
    "assessment-export": _("Activity Excel export"),
    "activity-log": _("Activity log"),
    "api-me": _("Account information"),
    "api-classes": _("Class list"),
    "api-roster": _("Subject roster"),
    "set_language": _("Language settings"),
    "login": _("Sign-in page"),
    "logout": _("Sign-out page"),
}

ACTION_NAMES = {
    "sign_in": _("Signed in"),
    "sign_in_failed": _("Sign-in failed"),
    "sign_out": _("Signed out"),
    "class_saved": _("Class saved"),
    "subject_saved": _("Subject saved"),
    "enrolment_saved": _("Student enrolment saved"),
    "enrolment_transferred": _("Student transferred"),
    "staff_created": _("Staff account created"),
    "staff_access_saved": _("Staff access updated"),
    "staff_archived": _("Staff archived"),
    "staff_deleted": _("Staff account deleted"),
    "assessment_created": _("Activity created"),
    "draft_saved": _("Draft saved"),
}

TARGET_TYPES = {
    "class-detail": "class",
    "class-edit": "class",
    "class_saved": "class",
    "subject-edit": "subject",
    "subject_saved": "subject",
    "user-detail": "staff",
    "user-edit": "staff",
    "user-delete": "staff",
    "staff_created": "staff",
    "staff_access_saved": "staff",
    "staff_archived": "staff",
    "staff_deleted": "staff",
    "student-edit": "enrolment",
    "student-transfer": "enrolment",
    "enrolment_saved": "enrolment",
    "enrolment_transferred": "enrolment",
    "student-create": "class",
    "assessment-create": "offering",
    "offering": "offering",
    "api-roster": "offering",
    "assessment": "assessment",
    "assessment-export": "assessment",
    "assessment_created": "assessment",
    "draft_saved": "assessment",
}

STAFF_ASSIGNMENT_FIELDS = (
    ("classes", "class", _("Primary class assignments")),
    ("offerings", "offering", _("Subject teaching assignments")),
)


def legacy_assignment_ids(details, field):
    for value in details.get(field, []):
        try:
            yield UUID(str(value))
        except ValueError:
            continue


def subject_name(subject):
    return subject.name_si if get_language() == "si" else subject.name_en


def class_name(school_class):
    return f"{school_class.label} · {school_class.year.label}"


def offering_name(offering):
    return f"{subject_name(offering.subject)} · {class_name(offering.school_class)}"


def target_names(events):
    keys = defaultdict(set)
    schools = {}
    for event in events:
        kind = TARGET_TYPES.get(event.route or event.action)
        if kind and event.entity_id:
            keys[kind].add(event.entity_id)
            schools[event.school_id] = event.school
        if event.action == "staff_access_saved" and "before" not in event.details:
            schools[event.school_id] = event.school
            for field, assignment_kind, _label in STAFF_ASSIGNMENT_FIELDS:
                keys[assignment_kind].update(legacy_assignment_ids(event.details, field))

    queries = {
        "class": (
            SchoolClass.objects.select_related("year", "grade"),
            "year__school_id",
            class_name,
        ),
        "subject": (Subject.objects.all(), "school_id", subject_name),
        "enrolment": (
            Enrolment.objects.filter(
                student__school_id=F("school_class__year__school_id")
            ).select_related("student", "school_class__year", "school_class__grade"),
            "school_class__year__school_id",
            lambda row: f"{row.student.display_id} · {class_name(row.school_class)}",
        ),
        "offering": (
            Offering.objects.filter(
                subject__school_id=F("school_class__year__school_id")
            ).select_related("subject", "school_class__year", "school_class__grade"),
            "school_class__year__school_id",
            offering_name,
        ),
        "assessment": (
            Assessment.objects.filter(
                offering__subject__school_id=F("offering__school_class__year__school_id")
            ).select_related(
                "offering__subject", "offering__school_class__year", "offering__school_class__grade"
            ),
            "offering__school_class__year__school_id",
            lambda row: f"{row.title} · {offering_name(row.offering)}",
        ),
    }
    labels = {}
    for kind, (queryset, school_field, label) in queries.items():
        if kind in keys:
            for row in queryset.filter(
                pk__in=keys[kind], **{f"{school_field}__in": schools}
            ).annotate(audit_school_id=F(school_field)):
                labels[kind, row.audit_school_id, row.pk] = label(row)
    if keys["staff"]:
        for school_id, school in schools.items():
            for user in school_staff(school, include_archived=True).filter(pk__in=keys["staff"]):
                labels["staff", school_id, user.pk] = user.username
    return labels


def request_action(event):
    page = PAGE_NAMES.get(event.route, _("an application page"))
    if event.action == "request" and event.status_code and event.status_code >= 400:
        return _("Attempted: %(page)s") % {"page": page}
    if event.method in {"GET", "HEAD"}:
        if event.route == "user-detail":
            return _("Viewed staff profile")
        if event.route == "assessment-export":
            return _("Requested an Excel export")
        return _("Opened: %(page)s") % {"page": page}
    return _("Submitted: %(page)s") % {"page": page}


def result_label(event):
    code = event.status_code
    if event.action == "sign_in_failed":
        return _("Failed"), "error"
    if code is None:
        return _("Recorded"), "success"
    if code < 300:
        return _("Completed"), "success"
    if code < 400:
        return _("Redirected"), "neutral"
    if code in (401, 403):
        return _("Access denied"), "error"
    if code == 404:
        return _("Not found"), "error"
    if code == 409:
        return _("Conflicting edit"), "error"
    if code == 422:
        return _("Validation failed"), "error"
    return (_("Server error") if code >= 500 else _("Request failed")), "error"


def business_summary(event):
    details = event.details
    if event.action == "subject_saved" and "code_before" in details and "code_after" in details:
        return _("Code changed from %(before)s to %(after)s") % {
            "before": details["code_before"],
            "after": details["code_after"],
        }
    if event.action == "draft_saved":
        marks = len(details.get("marks", {}))
        members = len(details.get("membership", {}))
        notes = []
        if marks:
            notes.append(
                ngettext("%(count)s mark changed", "%(count)s marks changed", marks)
                % {"count": marks}
            )
        if members:
            notes.append(
                ngettext("%(count)s membership changed", "%(count)s memberships changed", members)
                % {"count": members}
            )
        if details.get("group_added"):
            notes.append(_("Group added"))
        return " · ".join(map(str, notes))
    if event.action == "enrolment_saved" and details.get("active") is False:
        return _("Student withdrawn")
    if event.action == "staff_archived":
        return _("Sign-in revoked; history preserved")
    return ""


def staff_access_changes(event, labels):
    before = event.details.get("before")
    after = event.details.get("after")
    empty = _("None assigned")
    language = "si" if get_language() == "si" else "en"

    def assignments(snapshot, field):
        names = [
            name[language] if isinstance(name, dict) else name for name in snapshot[field].values()
        ]
        return ", ".join(sorted(names)) or empty

    def sign_in(active):
        return _("Enabled") if active else _("Disabled")

    if before is None or after is None:
        changes = [_("Previous access was not recorded. Saved access:")]
        for field, kind, label in STAFF_ASSIGNMENT_FIELDS:
            names = [
                str(labels.get((kind, event.school_id, pk), _("Unavailable assignment")))
                for pk in legacy_assignment_ids(event.details, field)
            ]
            changes.append(
                _("%(field)s: %(value)s")
                % {"field": label, "value": ", ".join(sorted(names)) or empty}
            )
        if "active" in event.details:
            changes.append(
                _("Account sign-in: %(value)s") % {"value": sign_in(event.details["active"])}
            )
        return changes

    changes = []
    for field, _kind, label in STAFF_ASSIGNMENT_FIELDS:
        if before[field].keys() != after[field].keys():
            changes.append(
                _("%(field)s: %(before)s → %(after)s")
                % {
                    "field": label,
                    "before": assignments(before, field),
                    "after": assignments(after, field),
                }
            )
    if before["active"] != after["active"]:
        changes.append(
            _("Account sign-in: %(before)s → %(after)s")
            % {"before": sign_in(before["active"]), "after": sign_in(after["active"])}
        )
    return changes or [_("No staff access changes.")]


def present_events(events):
    labels = target_names(events)
    for event in events:
        target_kind = TARGET_TYPES.get(event.route or event.action)
        target = labels.get((target_kind, event.school_id, event.entity_id))
        if not target and event.action == "staff_deleted":
            target = _("Removed account")
        if not target and event.entity_id == event.school_id:
            target = event.school.name
        outcome, tone = result_label(event)
        yield {
            "event": event,
            "action": request_action(event)
            if event.action == "request"
            else ACTION_NAMES.get(event.action, event.action.replace("_", " ").capitalize()),
            "target": target,
            "outcome": outcome,
            "tone": tone,
            "summary": business_summary(event),
            "changes": staff_access_changes(event, labels)
            if event.action == "staff_access_saved"
            else [],
            "raw_details": json.dumps(event.details, ensure_ascii=False, indent=2)
            if event.details
            else "",
        }
