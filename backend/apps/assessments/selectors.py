from django.db.models import F

from apps.academics.selectors import visible_offerings

from .models import Assessment


def visible_assessments(user, *, write=False):
    return (
        Assessment.objects.filter(
            offering__in=visible_offerings(user, write=write).order_by(),
            term__year=F("offering__school_class__year"),
        )
        .select_related("term", "offering__school_class__year", "offering__subject")
        .order_by("term__number", "title")
    )


def participants(assessment):
    return assessment.participants.select_related("enrolment__student", "group", "mark").order_by(
        "enrolment__student__display_id"
    )


def groups(assessment):
    return assessment.groups.select_related("mark").order_by("name")
