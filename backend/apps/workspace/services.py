from django.core.exceptions import PermissionDenied, ValidationError
from django.utils.translation import gettext as _

from apps.academics.models import ClassAssignment, Offering, SchoolClass, SubjectAssignment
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
    school_class = form.save()
    for subject in form.cleaned_data["subjects"]:
        Offering.objects.get_or_create(school_class=school_class, subject=subject)
    audit(school, actor, school_class, "class_saved")
    return school_class


def save_subject(actor, school, form):
    subject = form.save()
    audit(school, actor, subject, "subject_saved")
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


def school_staff(school):
    from django.db.models import Q

    return (
        User.objects.filter(
            Q(schoolrole__school=school)
            | Q(classassignment__school_class__year__school=school)
            | Q(subjectassignment__offering__school_class__year__school=school)
        )
        .distinct()
        .order_by("username")
    )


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


def create_staff(actor, school, form):
    user = form.save()
    SchoolRole.objects.create(user=user, school=school, role=SchoolRole.Role.MEMBER)
    audit(school, actor, user, "staff_created")
    return user


def save_staff(actor, school, user, values):
    user = User.objects.select_for_update().get(pk=user.pk)
    if protected_account(user) or not principal_schools(actor).filter(pk=school.pk).exists():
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
        {
            "active": user.is_active,
            "classes": [str(row.pk) for row in classes],
            "offerings": [str(row.pk) for row in offerings],
        },
    )
    return user
