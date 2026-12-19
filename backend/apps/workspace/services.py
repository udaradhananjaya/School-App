from datetime import date

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.academics.models import (
    AcademicYear,
    ClassAssignment,
    Grade,
    Offering,
    SchoolClass,
    Subject,
    SubjectAssignment,
    Term,
)
from apps.academics.selectors import principal_schools, visible_classes
from apps.accounts.models import SchoolRole, User
from apps.audit.models import AuditEvent
from apps.students.models import Enrolment, Student, SubjectEnrolment


def audit(school, actor, entity, action, details=None):
    AuditEvent.objects.create(
        school=school,
        actor=actor,
        entity_id=entity.pk,
        action=action,
        details=details or {},
    )


def save_class(actor, school, form):
    values = form.cleaned_data
    year, grade = values["year"], values["grade"]
    if isinstance(year, int):
        year, created = AcademicYear.objects.get_or_create(
            school=school,
            label=str(year),
            defaults={"starts_on": date(year, 1, 1), "ends_on": date(year, 12, 31)},
        )
        if created:
            Term.objects.bulk_create([Term(year=year, number=number) for number in range(1, 4)])
    if isinstance(grade, int):
        grade, _ = Grade.objects.get_or_create(school=school, level=grade)

    school_class = SchoolClass()
    if form.instance:
        school_class = SchoolClass.objects.select_for_update().get(pk=form.instance.pk)
        if (school_class.year_id, school_class.grade_id) != (
            year.pk,
            grade.pk,
        ) and school_class.has_linked_records():
            raise ValidationError(
                _("This class has linked records and cannot change year or grade.")
            )
    school_class.year = year
    school_class.grade = grade
    school_class.section = values["section"]
    school_class.medium = values["medium"]
    school_class.save()
    for subject in values["subjects"]:
        Offering.objects.get_or_create(school_class=school_class, subject=subject)
    audit(school, actor, school_class, "class_saved")
    return school_class


def save_subject(actor, school, form):
    previous_code = None
    if not form.instance._state.adding:
        previous_code = (
            Subject.objects.select_for_update()
            .values_list("code", flat=True)
            .get(pk=form.instance.pk)
        )
    subject = form.save()
    details = {}
    if previous_code is not None and previous_code != subject.code:
        details = {"code_before": previous_code, "code_after": subject.code}
    audit(school, actor, subject, "subject_saved", details)
    return subject


def save_enrolment(actor, school_class, enrolment, values):
    if not visible_classes(actor, roster=True).filter(pk=school_class.pk).exists():
        raise PermissionDenied
    school = school_class.year.school
    if enrolment is None:
        student = Student.objects.create(school=school, display_id=values["display_id"])
        enrolment = Enrolment.objects.create(student=student, school_class=school_class)
    else:
        enrolment = Enrolment.objects.select_for_update().get(pk=enrolment.pk)
        if not enrolment.active:
            raise ValidationError(_("This enrolment is already withdrawn."))
    choices = values["subjects"]
    if values.get("withdraw"):
        enrolment.active = False
        enrolment.save(update_fields=["active"])
        choices = choices.none()
    memberships = enrolment.subjectenrolment_set.all()
    memberships.exclude(offering__in=choices).filter(active=True).update(active=False)
    for offering in choices:
        SubjectEnrolment.objects.update_or_create(
            enrolment=enrolment,
            offering=offering,
            defaults={"active": True},
        )
    audit(
        school,
        actor,
        enrolment,
        "enrolment_saved",
        {
            "active": enrolment.active,
            "offerings": [str(offering.pk) for offering in choices],
        },
    )
    return enrolment


@transaction.atomic
def transfer_enrolment(actor, source, destination):
    origin = source.school_class
    school = origin.year.school
    if not principal_schools(actor).filter(pk=school.pk).exists():
        raise PermissionDenied
    if (
        destination.pk == origin.pk
        or destination.year_id != origin.year_id
        or destination.grade_id != origin.grade_id
        or source.student.school_id != school.pk
    ):
        raise ValidationError(
            _("Choose another class in the same school, grade and academic year.")
        )
    Student.objects.select_for_update().get(pk=source.student_id)
    source = Enrolment.objects.select_for_update().get(pk=source.pk)
    if not source.active:
        raise ValidationError(_("Only an active enrolment can be transferred."))
    if (
        Enrolment.objects.filter(
            student_id=source.student_id, school_class__year=origin.year, active=True
        )
        .exclude(pk=source.pk)
        .exists()
    ):
        raise ValidationError(_("This student already has another active enrolment this year."))

    active_subjects = source.subjectenrolment_set.filter(
        active=True,
        offering__school_class=origin,
        offering__subject__school=school,
    )
    common_offerings = list(
        Offering.objects.filter(
            school_class=destination,
            subject_id__in=active_subjects.values("offering__subject_id"),
        )
    )
    source.active = False
    source.save(update_fields=["active"])
    source.subjectenrolment_set.filter(active=True).update(active=False)
    successor = Enrolment.objects.create(
        student_id=source.student_id,
        school_class=destination,
        previous_enrolment=source,
    )
    SubjectEnrolment.objects.bulk_create(
        [SubjectEnrolment(enrolment=successor, offering=offering) for offering in common_offerings]
    )
    audit(
        school,
        actor,
        source,
        "enrolment_transferred",
        {
            "destination_enrolment": str(successor.pk),
            "destination_class": str(destination.pk),
            "carried_subjects": [str(offering.subject_id) for offering in common_offerings],
        },
    )
    return successor


def school_staff(school, *, include_archived=False):
    from django.db.models import Q

    users = User.objects.filter(
        Q(schoolrole__school=school)
        | Q(classassignment__school_class__year__school=school)
        | Q(subjectassignment__offering__school_class__year__school=school)
    )
    if not include_archived:
        users = users.filter(deleted_at__isnull=True)
    return users.distinct().order_by("username")


def protected_account(user):
    return (
        user.is_staff
        or user.is_superuser
        or user.schoolrole_set.filter(
            role=SchoolRole.Role.PRINCIPAL,
        ).exists()
    )


def can_set_active(user, school):
    return (
        user.schoolrole_set.filter(school=school, role=SchoolRole.Role.MEMBER).exists()
        and not user.schoolrole_set.exclude(school=school).exists()
        and not user.classassignment_set.exclude(school_class__year__school=school).exists()
        and not user.subjectassignment_set.exclude(
            offering__school_class__year__school=school
        ).exists()
    )


def can_delete_staff(actor, school, user):
    return (
        actor.pk != user.pk
        and user.deleted_at is None
        and not protected_account(user)
        and can_set_active(user, school)
    )


def staff_has_history(user):
    return any(
        rows.exists()
        for rows in (
            user.classassignment_set,
            user.subjectassignment_set,
            user.assessment_set,
            user.auditevent_set,
        )
    )


@transaction.atomic
def delete_staff(actor, school, user):
    user = User.objects.select_for_update().filter(pk=user.pk).first()
    if (
        user is None
        or not principal_schools(actor).filter(pk=school.pk).exists()
        or not can_delete_staff(actor, school, user)
    ):
        raise PermissionDenied
    if staff_has_history(user):
        user.classassignment_set.filter(active=True).update(active=False)
        user.subjectassignment_set.filter(active=True).update(active=False)
        user.is_active = False
        user.deleted_at = timezone.now()
        user.set_unusable_password()
        user.save(update_fields=["is_active", "deleted_at", "password"])
        audit(school, actor, user, "staff_archived")
    else:
        audit(school, actor, user, "staff_deleted")
        user.schoolrole_set.filter(school=school, role=SchoolRole.Role.MEMBER).delete()
        user.delete()


def create_staff(actor, school, form):
    user = form.save()
    SchoolRole.objects.create(user=user, school=school, role=SchoolRole.Role.MEMBER)
    audit(school, actor, user, "staff_created", {"must_change_password": user.must_change_password})
    return user


def staff_access_snapshot(user, classes, offerings):
    class_labels = {str(row.pk): f"{row.label} · {row.year.label}" for row in classes}
    subject_labels = {
        str(row.pk): {
            "en": f"{row.subject.name_en} · {row.school_class.label} · {row.school_class.year.label}",
            "si": f"{row.subject.name_si} · {row.school_class.label} · {row.school_class.year.label}",
        }
        for row in offerings
    }
    return {"active": user.is_active, "classes": class_labels, "offerings": subject_labels}


def save_staff(actor, school, user, values):
    user = User.objects.select_for_update().filter(pk=user.pk).first()
    if (
        user is None
        or user.deleted_at
        or protected_account(user)
        or not principal_schools(actor).filter(pk=school.pk).exists()
    ):
        raise PermissionDenied
    classes = list(values["classes"])
    offerings = list(values["offerings"])
    # Lock class rows before changing primary teachers to serialize competing assignments.
    current_classes = ClassAssignment.objects.filter(user=user, school_class__year__school=school)
    class_ids = set(current_classes.values_list("school_class_id", flat=True)) | {
        row.pk for row in classes
    }
    list(SchoolClass.objects.select_for_update().filter(pk__in=class_ids).order_by("pk"))
    for school_class in classes:
        if (
            ClassAssignment.objects.filter(school_class=school_class, active=True)
            .exclude(user=user)
            .exists()
        ):
            raise ValidationError(_("A selected class already has a primary teacher."))
    current_offerings = SubjectAssignment.objects.filter(
        user=user,
        offering__school_class__year__school=school,
        offering__subject__school=school,
    )
    before = staff_access_snapshot(
        user,
        SchoolClass.objects.filter(
            pk__in=current_classes.filter(active=True).values("school_class_id")
        ).select_related("year", "grade"),
        Offering.objects.filter(
            pk__in=current_offerings.filter(active=True).values("offering_id")
        ).select_related("subject", "school_class__year", "school_class__grade"),
    )
    current_classes.filter(active=True).exclude(school_class__in=classes).update(active=False)
    for school_class in classes:
        if not current_classes.filter(school_class=school_class, active=True).exists():
            # Keep historical primary-assignment rows rather than reassigning them.
            ClassAssignment.objects.create(school_class=school_class, user=user)
    SubjectAssignment.objects.filter(
        user=user, offering__school_class__year__school=school
    ).exclude(offering__in=offerings).filter(active=True).update(active=False)
    for offering in offerings:
        SubjectAssignment.objects.update_or_create(
            user=user, offering=offering, defaults={"active": True}
        )
    if "active" in values and can_set_active(user, school):
        user.is_active = values["active"]
        user.save(update_fields=["is_active"])
    audit(
        school,
        actor,
        user,
        "staff_access_saved",
        {"before": before, "after": staff_access_snapshot(user, classes, offerings)},
    )
    return user
