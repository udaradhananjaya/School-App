from itertools import groupby

from django.contrib.auth.decorators import login_required
from django.db.models import Exists, OuterRef
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from apps.assessments.selectors import visible_assessments

from .models import ClassAssignment
from .selectors import eligible_enrolments, subject_assignments, visible_classes, visible_offerings


def class_groups(user):
    for _, offerings in groupby(visible_offerings(user), key=lambda row: row.school_class_id):
        rows = list(offerings)
        yield rows[0].school_class, rows


@login_required
@require_safe
@never_cache
def dashboard(request):
    groups = dict((school_class.pk, rows) for school_class, rows in class_groups(request.user))
    primary_assignments = ClassAssignment.objects.filter(
        user=request.user, active=True, school_class=OuterRef("pk")
    )
    classes = sorted(
        visible_classes(request.user).annotate(is_primary=Exists(primary_assignments)),
        key=lambda school_class: not school_class.is_primary,
    )
    return render(
        request,
        "dashboard.html",
        {
            "class_groups": [(row, groups.get(row.pk, [])) for row in classes],
            "teaching_offering_ids": set(
                subject_assignments(request.user).values_list("offering_id", flat=True)
            ),
            "class_count": len(classes),
            "offering_count": sum(len(rows) for rows in groups.values()),
            "draft_count": visible_assessments(request.user).count(),
        },
    )


@login_required
@require_safe
@never_cache
def offering_detail(request, offering_id):
    offering = get_object_or_404(visible_offerings(request.user), pk=offering_id)
    return render(
        request,
        "offering.html",
        {
            "offering": offering,
            "roster": eligible_enrolments(offering),
            "assessments": visible_assessments(request.user).filter(offering=offering),
            "can_create": visible_offerings(request.user, write=True)
            .filter(pk=offering.pk)
            .exists(),
        },
    )


@require_safe
@never_cache
def me(request):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "authentication_required"}, status=401)
    return JsonResponse({"id": request.user.id, "username": request.user.get_username()})


@require_safe
@never_cache
def classes(request):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "authentication_required"}, status=401)
    return JsonResponse(
        {
            "classes": [
                {
                    "id": school_class.id,
                    "label": school_class.label,
                    "year": school_class.year.label,
                    "offerings": [
                        {"id": row.id, "subject": row.subject.name_en} for row in offerings
                    ],
                }
                for school_class, offerings in class_groups(request.user)
            ]
        }
    )


@require_safe
@never_cache
def roster(request, offering_id):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "authentication_required"}, status=401)
    offering = visible_offerings(request.user).filter(pk=offering_id).first()
    if offering is None:
        return JsonResponse({"error": "not_found"}, status=404)
    return JsonResponse(
        {
            "roster": [
                {"id": row.enrolment_id, "display_id": row.enrolment.student.display_id}
                for row in eligible_enrolments(offering)
            ]
        }
    )
