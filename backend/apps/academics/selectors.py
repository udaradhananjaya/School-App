from django.db.models import F, Q

from apps.accounts.models import SchoolRole
from apps.students.models import SubjectEnrolment

from .models import ClassAssignment, Offering, School, SchoolClass, SubjectAssignment


def principal_schools(user):
    if not user.is_authenticated or not user.is_active:
        return School.objects.none()
    return School.objects.filter(schoolrole__user=user, schoolrole__role=SchoolRole.Role.PRINCIPAL)


def visible_classes(user, *, roster=False):
    classes = SchoolClass.objects.filter(grade__school=F("year__school")).select_related(
        "year__school", "grade", "medium"
    )
    if not user.is_authenticated or not user.is_active:
        return classes.none()
    scope = Q(year__school__in=principal_schools(user)) | Q(
        pk__in=ClassAssignment.objects.filter(user=user, active=True).values("school_class")
    )
    if not roster:
        scope |= Q(pk__in=visible_offerings(user).order_by().values("school_class"))
    return classes.filter(scope).order_by(
        "-year__label", "year__school__name", "grade__level", "section"
    )


def subject_assignments(user):
    if not user.is_authenticated or not user.is_active:
        return SubjectAssignment.objects.none()
    return SubjectAssignment.objects.filter(user=user, active=True)


def visible_offerings(user, *, write=False):
    offerings = Offering.objects.filter(
        subject__school=F("school_class__year__school"),
        school_class__grade__school=F("school_class__year__school"),
    ).select_related("school_class__year", "school_class__grade", "school_class__medium", "subject")
    if not user.is_authenticated or not user.is_active:
        return offerings.none()
    scope = Q(pk__in=subject_assignments(user).values("offering"))
    if not write:
        classes = ClassAssignment.objects.filter(user=user, active=True).values("school_class")
        schools = principal_schools(user)
        scope |= Q(school_class__in=classes) | Q(school_class__year__school__in=schools)
    return offerings.filter(scope).order_by(
        "-school_class__year__label", "school_class_id", "subject__name_en"
    )


def eligible_enrolments(offering):
    return (
        SubjectEnrolment.objects.filter(
            offering=offering,
            active=True,
            enrolment__active=True,
            enrolment__school_class=offering.school_class,
            enrolment__student__school=offering.school_class.year.school_id,
        )
        .select_related("enrolment__student")
        .order_by("enrolment__student__display_id")
    )
