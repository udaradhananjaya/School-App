from dataclasses import dataclass
from decimal import Decimal
from uuid import UUID

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import F
from django.utils.translation import gettext as _

from apps.academics.selectors import eligible_enrolments, subject_assignments, visible_offerings
from apps.audit.models import AuditEvent

from .models import Assessment, GroupMark, MarkStatus, Participant, StudentGroup, StudentMark
from .selectors import groups, participants


class DraftConflict(Exception):
    pass


@dataclass(frozen=True)
class MarkValue:
    status: str
    score: Decimal | None


@dataclass(frozen=True)
class DraftChanges:
    revision: int
    marks: dict[UUID, MarkValue]
    memberships: dict[UUID, UUID | None]
    group_name: str = ""


def audit(assessment, actor, action, details):
    AuditEvent.objects.create(
        school_id=assessment.offering.school_class.year.school_id,
        actor=actor,
        action=action,
        entity_id=assessment.pk,
        details=details,
    )


def require_writer(actor, offering):
    # Lock the assignment so concurrent revocation and draft writes cannot pass each other.
    if not subject_assignments(actor).select_for_update().filter(offering=offering).first():
        raise PermissionDenied
    if not visible_offerings(actor, write=True).filter(pk=offering.pk).exists():
        raise PermissionDenied


@transaction.atomic
def create_assessment(actor, offering, *, term, title, criterion, category, mode, maximum):
    require_writer(actor, offering)
    if term.year_id != offering.school_class.year_id:
        raise ValidationError(_("Choose a term in this academic year."))
    if not maximum.is_finite() or maximum <= 0:
        raise ValidationError(_("Maximum score must be positive."))
    assessment = Assessment(
        offering=offering,
        term=term,
        teacher=actor,
        title=title,
        criterion=criterion,
        category=category,
        mode=mode,
        maximum=maximum,
    )
    assessment.full_clean(validate_unique=False, validate_constraints=False)
    assessment, created = Assessment.objects.get_or_create(
        offering=offering,
        term=term,
        title=title,
        defaults={
            "teacher": actor,
            "criterion": criterion,
            "category": category,
            "mode": mode,
            "maximum": maximum,
        },
    )
    if not created:
        raise ValidationError(_("An activity with this title already exists in this term."))
    Participant.objects.bulk_create(
        [
            Participant(assessment=assessment, enrolment_id=row.enrolment_id)
            for row in eligible_enrolments(offering)
        ]
    )
    audit(assessment, actor, "assessment_created", {"revision": 0})
    return assessment


def mark_value(row):
    mark = getattr(row, "mark", None)
    return MarkValue(mark.status, mark.score) if mark else MarkValue(MarkStatus.MISSING, None)


def serialise_mark(value):
    return {
        "status": str(value.status),
        "score": str(value.score) if value.score is not None else None,
    }


def validate_mark(value, maximum):
    if value.status not in MarkStatus.values:
        raise ValidationError(_("Choose a valid mark status."))
    if value.status == MarkStatus.SCORED:
        if value.score is None:
            raise ValidationError(_("Enter a score or choose another status."))
        if not value.score.is_finite() or not 0 <= value.score <= maximum:
            raise ValidationError(_("Score must be between zero and the activity maximum."))
        StudentMark._meta.get_field("score").run_validators(value.score)
    elif value.score is not None:
        raise ValidationError(_("Clear the score when using a non-scored status."))


def _group_edits(roster, group_rows, changes):
    if set(changes.memberships) - roster.keys():
        raise ValidationError(_("The membership list does not match this activity."))
    memberships = {key: row.group_id for key, row in roster.items()}
    for key, group_id in changes.memberships.items():
        old_id = memberships[key]
        if group_id == old_id:
            continue
        if group_id is not None and group_id not in group_rows:
            raise ValidationError(_("Choose a group from this activity."))
        if any(group_rows[item].sealed for item in (old_id, group_id) if item):
            raise ValidationError(_("Membership of a group that has been scored cannot change."))
        memberships[key] = group_id
    occupied = set(memberships.values())
    for group_id, row in group_rows.items():
        value = changes.marks.get(group_id, mark_value(row))
        if value.status == MarkStatus.SCORED and group_id not in occupied:
            raise ValidationError(_("Assign at least one student to each group being scored."))
    if changes.group_name and any(row.name == changes.group_name for row in group_rows.values()):
        raise ValidationError(_("A group with this name already exists."))
    return memberships


@transaction.atomic
def save_draft(actor, assessment, changes):
    require_writer(actor, assessment.offering)
    assessment = Assessment.objects.select_for_update().get(pk=assessment.pk)
    if assessment.revision != changes.revision:
        raise DraftConflict
    roster = {row.pk: row for row in participants(assessment)}
    is_group = assessment.mode == Assessment.Mode.GROUP
    group_rows = {row.pk: row for row in groups(assessment)} if is_group else {}
    mark_rows = group_rows if is_group else roster
    if changes.marks.keys() - mark_rows.keys():
        raise ValidationError(_("The mark rows do not match this activity."))
    for value in changes.marks.values():
        validate_mark(value, assessment.maximum)

    memberships = {}
    if is_group:
        memberships = _group_edits(roster, group_rows, changes)
    elif changes.memberships or changes.group_name:
        raise ValidationError(_("Only group activities can have groups."))

    changed_marks = {
        key: value for key, value in changes.marks.items() if value != mark_value(mark_rows[key])
    }
    changed_members = {
        key: group_id for key, group_id in memberships.items() if group_id != roster[key].group_id
    }
    # Keep the compare-and-swap even when running on SQLite, which lacks row locks.
    if not (changed_marks or changed_members or changes.group_name):
        return assessment.revision
    updated = Assessment.objects.filter(pk=assessment.pk, revision=changes.revision).update(
        revision=F("revision") + 1
    )
    if not updated:
        raise DraftConflict

    details = {"revision": changes.revision + 1, "marks": {}, "membership": {}}
    if changes.group_name:
        group = StudentGroup.objects.create(assessment=assessment, name=changes.group_name)
        details["group_added"] = str(group.pk)
    for key, group_id in changed_members.items():
        before = roster[key].group_id
        Participant.objects.filter(pk=key).update(group_id=group_id)
        details["membership"][str(key)] = {
            "before": str(before) if before else None,
            "after": str(group_id) if group_id else None,
        }
    for key, value in changed_marks.items():
        row = mark_rows[key]
        details["marks"][str(key)] = {
            "before": serialise_mark(mark_value(row)),
            "after": serialise_mark(value),
        }
        values = {"status": value.status, "score": value.score}
        if is_group:
            GroupMark.objects.update_or_create(group=row, defaults=values)
            if value.status == MarkStatus.SCORED and not row.sealed:
                StudentGroup.objects.filter(pk=key).update(sealed=True)
        else:
            StudentMark.objects.update_or_create(participant=row, defaults=values)
    audit(assessment, actor, "draft_saved", details)
    return changes.revision + 1
