from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import F
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from apps.academics.models import Subject
from apps.academics.selectors import principal_schools, visible_classes, visible_offerings
from apps.students.models import Enrolment

from . import forms, services


def staff_page(view=None, *, edit=False):
    def decorate(function):
        method_check = require_http_methods(["GET", "HEAD", "POST"]) if edit else require_safe
        return login_required(never_cache(method_check(function)))

    return decorate if view is None else decorate(view)


def posted(request):
    return request.POST if request.method == "POST" else None


def editor(request, form, title, back_url, save, success, *, note="", read_only=False):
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
        },
        status=422 if submitted else 200,
    )


def saved_redirect(name, *args):
    from django.urls import reverse

    return redirect(f"{reverse(name, args=args)}?saved=1")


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
    )


def enrolments_for(classes):
    return (
        Enrolment.objects.filter(
            school_class__in=classes.order_by(), student__school=F("school_class__year__school")
        )
        .select_related("student", "school_class__grade", "school_class__year")
        .order_by("-active", "school_class__section", "student__display_id")
    )


@staff_page
def classes(request):
    return render(
        request,
        "workspace/classes.html",
        {
            "classes": visible_classes(request.user),
            "schools": principal_schools(request.user).order_by("name"),
        },
    )


@staff_page
def class_detail(request, class_id):
    school_class = get_object_or_404(visible_classes(request.user), pk=class_id)
    can_roster = visible_classes(request.user, roster=True).filter(pk=class_id).exists()
    return render(
        request,
        "workspace/class_detail.html",
        {
            "school_class": school_class,
            "offerings": visible_offerings(request.user).filter(school_class=school_class),
            "can_roster": can_roster,
            "can_edit": principal_schools(request.user)
            .filter(pk=school_class.year.school_id)
            .exists(),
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
    )


@staff_page
def subjects(request):
    schools = principal_schools(request.user)
    return render(
        request,
        "workspace/subjects.html",
        {
            "schools": schools.order_by("name"),
            "catalogue": Subject.objects.filter(school__in=schools)
            .select_related("school")
            .order_by("name_en"),
            "offerings": visible_offerings(request.user),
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
    search = request.GET.get("q", "").strip()[:32]
    rows = enrolments_for(classes).filter(student__display_id__icontains=search)
    return render(
        request, "workspace/students.html", {"classes": classes, "students": rows, "search": search}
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
    return editor(
        request,
        form,
        _("Edit student enrolment") if enrolment else _("Add synthetic student"),
        reverse("class-detail", args=[class_id]),
        lambda: services.save_enrolment(request.user, school_class, enrolment, form.cleaned_data),
        lambda obj: saved_redirect("student-edit", class_id, obj.pk),
        note=f"{school_class.label} · {school_class.year.label}",
        read_only=enrolment is not None and not enrolment.active,
    )


@staff_page
def users(request):
    schools = principal_schools(request.user).order_by("name")
    if not schools.exists():
        raise Http404
    groups = [
        (
            school,
            [
                (user, not services.protected_account(user))
                for user in services.school_staff(school)
            ],
        )
        for school in schools
    ]
    return render(request, "workspace/users.html", {"groups": groups})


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
        reverse("users"),
        lambda: services.save_staff(request.user, school, user, form.cleaned_data),
        lambda obj: saved_redirect("user-edit", school.pk, obj.pk),
        note=user.get_username(),
    )
