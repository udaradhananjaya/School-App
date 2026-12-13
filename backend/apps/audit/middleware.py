import logging
from uuid import UUID

from django.db import DatabaseError
from django.db.models import F

from apps.academics.models import ClassAssignment, Offering, SchoolClass, SubjectAssignment
from apps.accounts.models import SchoolRole
from apps.assessments.models import Assessment

from .models import AuditEvent

logger = logging.getLogger(__name__)


def actor_schools(actor):
    if actor is None:
        return set()
    roles = SchoolRole.objects.filter(user=actor).values_list("school_id", flat=True)
    classes = ClassAssignment.objects.filter(
        user=actor, active=True, school_class__grade__school=F("school_class__year__school")
    ).values_list("school_class__year__school_id", flat=True)
    subjects = SubjectAssignment.objects.filter(
        user=actor,
        active=True,
        offering__subject__school=F("offering__school_class__year__school"),
        offering__school_class__grade__school=F("offering__school_class__year__school"),
    ).values_list("offering__school_class__year__school_id", flat=True)
    return set(roles.union(classes, subjects))


def target_for(kwargs, schools):
    if not schools:
        return None, None
    if school := kwargs.get("school_id"):
        if school not in schools:
            return None, None
        target = next(
            (kwargs[key] for key in ("user_id", "subject_id", "class_id") if key in kwargs), school
        )
        return school, target
    lookups = (
        ("class_id", SchoolClass, "year__school_id"),
        ("offering_id", Offering, "school_class__year__school_id"),
        ("assessment_id", Assessment, "offering__school_class__year__school_id"),
    )
    for key, model, school_field in lookups:
        if object_id := kwargs.get(key):
            school = (
                model.objects.filter(pk=object_id, **{f"{school_field}__in": schools})
                .values_list(school_field, flat=True)
                .first()
            )
            return school, (kwargs.get("enrolment_id") or object_id) if school else None
    return None, None


class ActivityAuditMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        before = request.user if request.user.is_authenticated else None
        response = self.get_response(request)
        actor = before or (request.user if request.user.is_authenticated else None)
        match = request.resolver_match
        route = match.view_name if match and match.url_name else "unresolved"
        sign_in = route == "login" and request.method == "POST"
        if actor is None and not sign_in:
            return response
        action = "request"
        if sign_in:
            action = (
                "sign_in" if actor is not None and response.status_code == 302 else "sign_in_failed"
            )
        elif route == "logout" and request.method == "POST" and not request.user.is_authenticated:
            action = "sign_out"

        try:
            schools = actor_schools(actor)
            school, target = None, None
            if (
                match
                and response.status_code < 400
                and not getattr(actor, "must_change_password", False)
            ):
                school, target = target_for(match.kwargs, schools)
            method = (
                request.method
                if request.method
                in {
                    "GET",
                    "HEAD",
                    "POST",
                    "PUT",
                    "PATCH",
                    "DELETE",
                    "OPTIONS",
                }
                else "OTHER"
            )
            AuditEvent.objects.bulk_create(
                [
                    AuditEvent(
                        school_id=school_id,
                        actor=actor,
                        entity_id=target if isinstance(target, UUID) else None,
                        action=action,
                        route=route,
                        method=method,
                        status_code=response.status_code,
                    )
                    for school_id in ({school} if school else schools or {None})
                ]
            )
        except DatabaseError:
            logger.exception("Could not record application activity.")
        return response
