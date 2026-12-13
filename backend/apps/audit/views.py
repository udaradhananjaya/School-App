from uuid import UUID

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q, Value
from django.db.models.functions import Concat
from django.http import Http404
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from apps.academics.selectors import principal_schools

from .forms import AuditFilters
from .models import AuditEvent
from .presentation import ACTION_NAMES, PAGE_NAMES, present_events

AUTH_ACTIONS = ("sign_in", "sign_in_failed", "sign_out")


@login_required
@never_cache
@require_safe
def activity_log(request):
    schools = principal_schools(request.user).order_by("name")
    if not schools.exists():
        raise Http404
    filters = AuditFilters(schools, request.GET)
    filters.is_valid()
    values = filters.cleaned_data
    events = AuditEvent.objects.filter(school__in=schools).select_related("school", "actor")
    if query := values.get("q"):
        events = events.alias(
            actor_name=Concat("actor__first_name", Value(" "), "actor__last_name")
        )
        name = query.casefold()
        search = (
            Q(actor__username__icontains=query)
            | Q(actor_name__icontains=query)
            | Q(action__icontains=query.replace(" ", "_"))
            | Q(route__icontains=query)
            | Q(
                action__in=[
                    key for key, label in ACTION_NAMES.items() if name in str(label).casefold()
                ]
            )
            | Q(
                route__in=[
                    key for key, label in PAGE_NAMES.items() if name in str(label).casefold()
                ]
            )
        )
        try:
            identifier = UUID(query)
        except ValueError:
            pass
        else:
            search |= Q(entity_id=identifier) | Q(pk=identifier)
        events = events.filter(search)
    for field, lookup in {
        "school": "school",
        "after": "created_at__date__gte",
        "before": "created_at__date__lte",
    }.items():
        if values.get(field):
            events = events.filter(**{lookup: values[field]})
    kind_filters = {
        "change": Q(method=""),
        "request": Q(action="request"),
        "auth": Q(action__in=AUTH_ACTIONS),
    }
    if kind := values.get("kind"):
        events = events.filter(kind_filters[kind])
    if result := values.get("result"):
        if result == "error":
            events = events.filter(Q(status_code__gte=400) | Q(action="sign_in_failed"))
        else:
            events = events.filter(
                status_code__range=(int(result) * 100, int(result) * 100 + 99)
            ).exclude(action="sign_in_failed")

    page = Paginator(events.order_by("-created_at", "-pk"), 50).get_page(request.GET.get("page"))
    return render(
        request,
        "workspace/activity_log.html",
        {
            "filters": filters,
            "page": page,
            "rows": list(present_events(page.object_list)),
        },
    )
