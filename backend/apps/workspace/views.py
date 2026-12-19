from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Case, CharField, Count, F, Prefetch, Q, Value, When
from django.db.models.functions import Cast, Concat
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import get_language
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods, require_safe

from apps.academics.models import ClassAssignment, Subject, SubjectAssignment
from apps.academics.selectors import principal_schools, visible_classes, visible_offerings
from apps.accounts.models import User
from apps.assessments.selectors import visible_assessments
from apps.students.models import Enrolment

from . import forms, services


def staff_page(view=None, *, edit=False):
    def decorate(function):
        method_check = require_http_methods(["GET", "HEAD", "POST"]) if edit else require_safe
        return login_required(never_cache(method_check(function)))

    return decorate if view is None else decorate(view)


def posted(request):
    return request.POST if request.method == "POST" else None


def editor(request, form, title, back_url, save, success, *, note="", read_only=False, extra=None):
    submitted = request.method == "POST"
    if submitted and read_only:
        raise Http404
    if submitted and form.is_valid():
        try:
            with transaction.atomic():
                obj = save()
        except IntegrityError:
            form.add_error(
                None, _("That record conflicts with an existing record. Reload and try again.")
            )
        except ValidationError as error:
            form.add_error(None, error)
        else:
            return success(obj)
    return render(
        request,
        "workspace/editor.html",
        {
            "form": form,
            "title": title,
            "back_url": back_url,
            "note": note,
            "read_only": read_only,
            "saved": request.GET.get("saved") == "1" and not submitted,
            **(extra or {}),
        },
        status=422 if submitted else 200,
    )


def saved_redirect(name, *args):
    from django.urls import reverse

    return redirect(f"{reverse(name, args=args)}?saved=1")


@sensitive_post_parameters("first_name", "last_name", "address", "phone_number", "staff_id_number")
@staff_page(edit=True)
def profile(request):
    from django.urls import reverse

    form = forms.ProfileForm(posted(request), instance=request.user)
    return editor(
        request,
        form,
        _("Edit profile"),
        reverse("dashboard"),
        form.save,
        lambda _: saved_redirect("profile"),
        note=request.user.get_username(),
        extra={"profile_setup_pending": request.user.profile_setup_pending},
    )


@staff_page(edit=True)
def preferences(request):
    member = User.objects.get(pk=request.user.pk)
    form = forms.PreferencesForm(posted(request), instance=member)
    return editor(
        request,
        form,
        _("Settings"),
        reverse("dashboard"),
        form.save,
        lambda _: saved_redirect("preferences"),
        extra={"submit_label": _("Save settings")},
    )


def enrolments_for(classes):
    return (
        Enrolment.objects.filter(
            school_class__in=classes.order_by(), student__school=F("school_class__year__school")
        )
        .select_related("student", "school_class__grade", "school_class__year__school")
        .annotate(
            roster_status=Case(
                When(active=True, then=Value("active")),
                When(next_enrolment__isnull=False, then=Value("transferred")),
                default=Value("withdrawn"),
            )
        )
        .order_by("-active", "school_class__section", "student__display_id")
    )


@staff_page
def classes(request):
    scoped_classes = visible_classes(request.user)
    filters = forms.ClassDirectoryFilters(scoped_classes, request.GET)
    filters.is_valid()
    values = filters.cleaned_data
    rows = scoped_classes
    if query := values.get("q"):
        rows = rows.alias(class_label=Concat(Cast("grade__level", CharField()), "section")).filter(
            Q(class_label__icontains=query)
            | Q(year__school__name__icontains=query)
            | Q(medium__name_en__icontains=query)
            | Q(medium__name_si__icontains=query)
        )
    for field, lookup in {"year": "year_id", "grade": "grade__level", "medium": "medium"}.items():
        if values.get(field) not in (None, ""):
            rows = rows.filter(**{lookup: values[field]})

    roster_scope = visible_classes(request.user, roster=True).order_by().values("pk")
    offering_scope = visible_offerings(request.user).order_by().values("pk")
    rows = rows.annotate(
        subject_count=Count("offering", filter=Q(offering__in=offering_scope), distinct=True),
        student_count=Case(
            When(
                pk__in=roster_scope,
                then=Count(
                    "enrolment",
                    filter=Q(
                        enrolment__active=True, enrolment__student__school_id=F("year__school_id")
                    ),
                    distinct=True,
                ),
            ),
            default=Value(None),
        ),
    )
    labels = {
        "class": _("Class"),
        "year": _("Academic year"),
        "medium": _("Teaching medium"),
        "school": _("School"),
        "students": _("Active students"),
        "subjects": _("Subject offerings"),
    }
    sort, descending, headers = table_sort(request.GET, labels, default="class")
    fields = {
        "class": ("grade__level", "section"),
        "year": ("year__label",),
        "medium": (("medium__name_si" if get_language() == "si" else "medium__name_en"),),
        "school": ("year__school__name",),
        "students": ("student_count",),
        "subjects": ("subject_count",),
    }
    ordering = [
        F(field).desc(nulls_last=True) if descending else F(field).asc(nulls_last=True)
        for field in fields[sort]
    ]
    return render(
        request,
        "workspace/classes.html",
        {
            "classes": rows.order_by(*ordering, "grade__level", "section", "pk"),
            "schools": principal_schools(request.user).order_by("name"),
            "filters": filters,
            "headers": headers,
            "sort": sort,
            "direction": "desc" if descending else "asc",
        },
    )


@staff_page
def class_detail(request, class_id):
    school_class = get_object_or_404(visible_classes(request.user), pk=class_id)
    can_roster = visible_classes(request.user, roster=True).filter(pk=class_id).exists()
    can_edit = principal_schools(request.user).filter(pk=school_class.year.school_id).exists()
    offerings = visible_offerings(request.user).filter(school_class=school_class)
    primary_assignment = None
    if can_edit:
        primary_assignment = (
            ClassAssignment.objects.filter(school_class=school_class, active=True)
            .select_related("user")
            .first()
        )
        offerings = offerings.prefetch_related(
            Prefetch(
                "subjectassignment_set",
                queryset=SubjectAssignment.objects.filter(active=True)
                .select_related("user")
                .order_by("user__first_name", "user__last_name", "user__username"),
                to_attr="active_teachers",
            )
        )
    return render(
        request,
        "workspace/class_detail.html",
        {
            "school_class": school_class,
            "offerings": offerings,
            "can_roster": can_roster,
            "can_edit": can_edit,
            "primary_assignment": primary_assignment,
            "students": enrolments_for(
                visible_classes(request.user, roster=True).filter(pk=class_id)
            ),
        },
    )


@staff_page(edit=True)
def class_edit(request, school_id, class_id=None):
    from django.urls import reverse

    school = get_object_or_404(principal_schools(request.user), pk=school_id)
    school_class = None
    if class_id:
        school_class = get_object_or_404(
            visible_classes(request.user), pk=class_id, year__school=school
        )
    form = forms.SchoolClassForm(school, data=posted(request), instance=school_class)
    return editor(
        request,
        form,
        _("Edit class") if class_id else _("Add class"),
        reverse("class-detail", args=[class_id]) if class_id else reverse("classes"),
        lambda: services.save_class(request.user, school, form),
        lambda obj: saved_redirect("class-edit", school.pk, obj.pk),
        note=school.name,
        extra={"class_offering_editor": True},
    )


@staff_page
def subjects(request):
    schools = list(principal_schools(request.user).order_by("name"))
    scoped_offerings = visible_offerings(request.user)
    filters = forms.SubjectFilters(visible_classes(request.user), request.GET)
    filters.is_valid()
    values = filters.cleaned_data
    offerings = scoped_offerings.order_by(
        "school_class__grade__level", "school_class__section", "-school_class__year__label", "pk"
    )
    by_class = values.get("school_class")
    by_year = values.get("year")
    if by_class:
        offerings = offerings.filter(school_class=by_class)
    if by_year:
        offerings = offerings.filter(school_class__year_id=by_year)

    rows = Subject.objects.filter(
        Q(school__in=schools) | Q(pk__in=scoped_offerings.order_by().values("subject_id"))
    ).select_related("school")
    if query := values.get("q"):
        rows = rows.filter(
            Q(name_en__icontains=query) | Q(name_si__icontains=query) | Q(code__icontains=query)
        )
    if values.get("availability") == "unassigned":
        rows = rows.exclude(pk__in=scoped_offerings.order_by().values("subject_id"))
    if by_class or by_year or values.get("availability") == "offered":
        rows = rows.filter(pk__in=offerings.order_by().values("subject_id"))
    rows = rows.prefetch_related(
        Prefetch("offering_set", queryset=offerings, to_attr="listed_offerings")
    )
    labels = {"subject": _("Subject"), "code": _("Subject code"), "class": _("Offered in")}
    sort, descending, headers = table_sort(request.GET, labels, default="subject")

    def class_keys(subject):
        return tuple(
            (
                row.school_class.grade.level,
                row.school_class.section.casefold(),
                row.school_class.year.label,
            )
            for row in subject.listed_offerings
        )

    keys = {
        "subject": lambda row: forms.translated_name(row).casefold(),
        "code": lambda row: row.code.casefold(),
        "class": class_keys,
    }
    rows = sorted(
        rows,
        key=lambda row: (keys[sort](row), row.school.name, row.code, row.pk),
        reverse=descending,
    )
    if sort == "class":
        rows.sort(key=lambda row: not row.listed_offerings)
    return render(
        request,
        "workspace/subjects.html",
        {
            "schools": schools,
            "editable_school_ids": {school.pk for school in schools},
            "subject_rows": rows,
            "filters": filters,
            "headers": headers,
            "sort": sort,
            "direction": "desc" if descending else "asc",
        },
    )


@staff_page(edit=True)
def subject_edit(request, school_id, subject_id=None):
    from django.urls import reverse

    school = get_object_or_404(principal_schools(request.user), pk=school_id)
    subject = get_object_or_404(Subject, pk=subject_id, school=school) if subject_id else None
    form = forms.SubjectForm(school, data=posted(request), instance=subject)
    return editor(
        request,
        form,
        _("Edit subject") if subject_id else _("Add subject"),
        reverse("subjects"),
        lambda: services.save_subject(request.user, school, form),
        lambda obj: saved_redirect("subject-edit", school.pk, obj.pk),
        note=school.name,
    )


@staff_page
def students(request):
    classes = visible_classes(request.user, roster=True)
    if not classes.exists():
        raise Http404
    filters = forms.StudentFilters(classes, request.GET)
    filters.is_valid()
    values = filters.cleaned_data
    rows = enrolments_for(classes).filter(student__display_id__icontains=values.get("q", ""))
    if values.get("school_class"):
        rows = rows.filter(school_class=values["school_class"])
    if values.get("year"):
        rows = rows.filter(school_class__year_id=values["year"])
    if values.get("status"):
        rows = rows.filter(roster_status=values["status"])
    ordering = {
        "student": ("student__display_id",),
        "class": (
            "school_class__grade__level",
            "school_class__section",
            "school_class__year__label",
        ),
        "status": ("roster_status",),
    }
    labels = {"student": _("Student"), "class": _("Class"), "status": _("Status")}
    sort, descending, headers = table_sort(request.GET, labels, default="student")
    prefix = "-" if descending else ""
    rows = rows.order_by(
        *(prefix + field for field in ordering[sort]), "student__display_id", "-active", "pk"
    )
    return render(
        request,
        "workspace/students.html",
        {
            "filters": filters,
            "students": rows,
            "headers": headers,
            "sort": sort,
            "direction": "desc" if descending else "asc",
        },
    )


def table_sort(query, labels, *, default):
    sort = query.get("sort")
    if sort not in labels:
        sort = default
    descending = query.get("direction") == "desc"
    headers = []
    for key, label in labels.items():
        params = query.copy()
        params["sort"] = key
        params["direction"] = "desc" if sort == key and not descending else "asc"
        current = ("descending" if descending else "ascending") if key == sort else ""
        headers.append((label, params.urlencode(), current))
    return sort, descending, headers


@staff_page(edit=True)
def student_add(request):
    classes = visible_classes(request.user, roster=True)
    if not classes.exists():
        raise Http404
    form = forms.StudentCreateForm(
        classes, data=posted(request), initial={"school_class": request.GET.get("class")}
    )
    return editor(
        request,
        form,
        _("Add synthetic student"),
        reverse("students"),
        lambda: services.save_enrolment(
            request.user, form.cleaned_data["school_class"], None, form.cleaned_data
        ),
        lambda obj: saved_redirect("student-edit", obj.school_class_id, obj.pk),
        extra={"class_subject_picker": True},
    )


def transfer_destinations(user, school_class):
    return (
        visible_classes(user, roster=True)
        .filter(
            year__school__in=principal_schools(user),
            year_id=school_class.year_id,
            grade_id=school_class.grade_id,
        )
        .exclude(pk=school_class.pk)
    )


@staff_page(edit=True)
def student_transfer(request, class_id, enrolment_id):
    classes = visible_classes(request.user, roster=True).filter(
        year__school__in=principal_schools(request.user)
    )
    source = get_object_or_404(enrolments_for(classes), pk=enrolment_id, school_class_id=class_id)
    if not source.active:
        raise Http404
    form = forms.StudentTransferForm(
        transfer_destinations(request.user, source.school_class), data=posted(request)
    )
    return editor(
        request,
        form,
        _("Transfer student"),
        reverse("student-edit", args=[class_id, enrolment_id]),
        lambda: services.transfer_enrolment(request.user, source, form.cleaned_data["destination"]),
        lambda obj: saved_redirect("student-edit", obj.school_class_id, obj.pk),
        note=_(
            "Shared subject enrolments carry over. Previous marks stay with the original class."
        ),
    )


@staff_page(edit=True)
def student_edit(request, class_id, enrolment_id=None):
    from django.urls import reverse

    classes = visible_classes(request.user, roster=True).filter(pk=class_id)
    school_class = get_object_or_404(classes)
    enrolment = (
        get_object_or_404(enrolments_for(classes), pk=enrolment_id) if enrolment_id else None
    )
    form = forms.EnrolmentForm(school_class, enrolment, data=posted(request))
    history = []
    past_activities = []
    transfer_url = ""
    read_only_reason = ""
    if enrolment:
        scoped = enrolments_for(visible_classes(request.user, roster=True))
        history = scoped.filter(pk=enrolment.previous_enrolment_id) | scoped.filter(
            previous_enrolment=enrolment
        )
        if enrolment.roster_status == "transferred":
            read_only_reason = _("This student transferred to another class.")
            past_activities = visible_assessments(request.user).filter(
                participants__enrolment=enrolment, offering__school_class=school_class
            )
        if enrolment.active and transfer_destinations(request.user, school_class).exists():
            transfer_url = reverse("student-transfer", args=[class_id, enrolment.pk])
    return editor(
        request,
        form,
        _("Edit student enrolment") if enrolment else _("Add synthetic student"),
        reverse("class-detail", args=[class_id]),
        lambda: services.save_enrolment(request.user, school_class, enrolment, form.cleaned_data),
        lambda obj: saved_redirect("student-edit", class_id, obj.pk),
        note=f"{school_class.label} · {school_class.year.label}",
        read_only=enrolment is not None and not enrolment.active,
        extra={
            "enrolment_history": history,
            "past_activities": past_activities,
            "transfer_url": transfer_url,
            "read_only_reason": read_only_reason,
        },
    )


@staff_page
def users(request):
    schools = principal_schools(request.user).order_by("name")
    if not schools.exists():
        raise Http404
    filters = forms.StaffFilters(schools, request.GET)
    filters.is_valid()
    values = filters.cleaned_data
    selected_schools = [values["school"]] if values.get("school") else schools
    rows = []
    for school in selected_schools:
        staff = services.school_staff(school)
        if query := values.get("q"):
            staff = staff.annotate(full_name=Concat("first_name", Value(" "), "last_name")).filter(
                Q(username__icontains=query) | Q(full_name__icontains=query)
            )
        if values.get("status"):
            staff = staff.filter(is_active=values["status"] == "active")
        for member in staff:
            protected = services.protected_account(member)
            access = "protected" if protected else "managed"
            if not values.get("access") or values["access"] == access:
                rows.append((school, member, protected))
    labels = {
        "username": _("Login ID"),
        "name": _("Name"),
        "school": _("School"),
        "status": _("Status"),
        "access": _("Access"),
    }
    sort, descending, headers = table_sort(request.GET, labels, default="username")
    keys = {
        "username": lambda school, member, protected: member.username.casefold(),
        "name": lambda school, member, protected: member.get_full_name().casefold(),
        "school": lambda school, member, protected: school.name.casefold(),
        "status": lambda school, member, protected: not member.is_active,
        "access": lambda school, member, protected: protected,
    }
    rows.sort(
        key=lambda row: (keys[sort](*row), row[1].username.casefold(), row[0].pk, row[1].pk),
        reverse=descending,
    )
    return render(
        request,
        "workspace/users.html",
        {
            "schools": schools,
            "staff_rows": rows,
            "filters": filters,
            "headers": headers,
            "sort": sort,
            "direction": "desc" if descending else "asc",
        },
    )


@staff_page
def user_detail(request, school_id, user_id):
    school = get_object_or_404(principal_schools(request.user), pk=school_id)
    member = get_object_or_404(services.school_staff(school), pk=user_id)
    protected = services.protected_account(member)
    can_delete = services.can_delete_staff(request.user, school, member)
    assigned = visible_offerings(request.user).filter(
        school_class__year__school=school,
        subjectassignment__user=member,
        subjectassignment__active=True,
    )
    return render(
        request,
        "workspace/user_detail.html",
        {
            "school": school,
            "member": member,
            "protected": protected,
            "can_delete": can_delete,
            "show_private": member.pk == request.user.pk or can_delete,
            "class_assignments": visible_classes(request.user).filter(
                year__school=school,
                classassignment__user=member,
                classassignment__active=True,
            ),
            "offerings": assigned,
        },
    )


@staff_page(edit=True)
def user_delete(request, school_id, user_id):
    school = get_object_or_404(principal_schools(request.user), pk=school_id)
    member = get_object_or_404(services.school_staff(school), pk=user_id)
    if not services.can_delete_staff(request.user, school, member):
        raise Http404
    note = (
        _("This account has history. It will be archived and won't be able to sign in.")
        if services.staff_has_history(member)
        else _("This unused account will be permanently deleted.")
    )
    return editor(
        request,
        forms.StaffDeleteForm(posted(request)),
        _("Delete staff user"),
        reverse("user-detail", args=[school.pk, member.pk]),
        lambda: services.delete_staff(request.user, school, member),
        lambda _: saved_redirect("users"),
        note=note,
        extra={
            "record_label": member.username,
            "submit_label": _("Delete staff user"),
            "danger": True,
        },
    )


@staff_page(edit=True)
def user_create(request, school_id):
    from django.urls import reverse

    school = get_object_or_404(principal_schools(request.user), pk=school_id)
    form = forms.StaffCreateForm(posted(request))
    return editor(
        request,
        form,
        _("Add staff user"),
        reverse("users"),
        lambda: services.create_staff(request.user, school, form),
        lambda obj: saved_redirect("user-edit", school.pk, obj.pk),
        note=school.name,
    )


@staff_page(edit=True)
def user_edit(request, school_id, user_id):
    from django.urls import reverse

    school = get_object_or_404(principal_schools(request.user), pk=school_id)
    user = get_object_or_404(services.school_staff(school), pk=user_id)
    if services.protected_account(user):
        raise Http404
    form = forms.StaffAssignmentsForm(
        school,
        user,
        can_set_active=services.can_set_active(user, school),
        data=posted(request),
    )
    return editor(
        request,
        form,
        _("Manage staff access"),
        reverse("user-detail", args=[school.pk, user.pk]),
        lambda: services.save_staff(request.user, school, user, form.cleaned_data),
        lambda obj: saved_redirect("user-edit", school.pk, obj.pk),
        note=user.get_username(),
        extra={"staff_assignment_editor": True},
    )
