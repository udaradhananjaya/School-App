from io import BytesIO

from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import OperationalError, connection
from django.http import FileResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from apps.academics.selectors import visible_offerings
from apps.reports.activity import activity_report, write_workbook

from .forms import AssessmentForm, DraftForm
from .selectors import groups, participants, visible_assessments
from .services import DraftConflict, create_assessment, save_draft


@login_required
@require_http_methods(["GET", "HEAD", "POST"])
@never_cache
def create(request, offering_id):
    offering = get_object_or_404(visible_offerings(request.user, write=True), pk=offering_id)
    form = AssessmentForm(offering, request.POST if request.method == "POST" else None)
    if form.is_valid():
        try:
            assessment = create_assessment(request.user, offering, **form.cleaned_data)
        except ValidationError as error:
            # Model validation may reference fields that aren't part of this form.
            form.add_error(None, ValidationError(error.messages))
        else:
            return redirect("assessment", assessment.pk)
    return render(
        request,
        "assessment_create.html",
        {"form": form, "offering": offering},
        status=422 if request.method == "POST" else 200,
    )


@login_required
@require_http_methods(["GET", "HEAD", "POST"])
@never_cache
def detail(request, assessment_id):
    posting = request.method == "POST"
    visible = visible_assessments(request.user, write=posting)
    assessment = get_object_or_404(visible, pk=assessment_id)
    can_write = (
        posting or visible_assessments(request.user, write=True).filter(pk=assessment_id).exists()
    )
    roster = list(participants(assessment))
    group_rows = list(groups(assessment))
    form = DraftForm(assessment, roster, group_rows, request.POST if posting else None)
    response_status = 200
    conflict = False
    if posting:
        response_status = 422
        try:
            posted_revision = form["revision"].field.to_python(request.POST.get("revision"))
        except ValidationError:
            posted_revision = None
        try:
            if posted_revision is not None and posted_revision != assessment.revision:
                raise DraftConflict
            if form.is_valid():
                save_draft(request.user, assessment, form.changes())
                return redirect(f"{request.path}?saved=1")
        except ValidationError as error:
            form.add_error(None, error)
        except DraftConflict:
            conflict = True
        except OperationalError as error:
            # SQLite cannot upgrade all concurrent read transactions into writers.
            if connection.vendor != "sqlite" or "locked" not in str(error).lower():
                raise
            conflict = True
        if conflict:
            form.add_error(
                None,
                _("The draft changed or is being saved elsewhere. Reload before saving again."),
            )
            response_status = 409
    return render(
        request,
        "assessment.html",
        {
            "assessment": assessment,
            "form": form,
            "editable_groups": [row for row in group_rows if not row.sealed],
            "can_write": can_write,
            "conflict": conflict,
            "saved": not posting and request.GET.get("saved") == "1",
            "report": activity_report(assessment),
        },
        status=response_status,
    )


@login_required
@require_safe
@never_cache
def export(request, assessment_id):
    assessment = get_object_or_404(visible_assessments(request.user), pk=assessment_id)
    output = BytesIO()
    write_workbook(output, assessment, activity_report(assessment))
    output.seek(0)
    return FileResponse(output, as_attachment=True, filename="synthetic-activity.xlsx")
