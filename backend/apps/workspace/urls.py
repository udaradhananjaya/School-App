from django.contrib.auth import views as auth
from django.urls import path, reverse_lazy

from apps.accounts.views import StaffPasswordChangeView

from . import forms, views

urlpatterns = [
    path("settings/", views.preferences, name="preferences"),
    path("profile/", views.profile, name="profile"),
    path(
        "profile/password/",
        StaffPasswordChangeView.as_view(
            form_class=forms.StaffPasswordChangeForm,
            template_name="workspace/password.html",
            success_url=reverse_lazy("password_change_done"),
        ),
        name="password_change",
    ),
    path(
        "profile/password/done/",
        auth.PasswordChangeDoneView.as_view(
            template_name="workspace/password_done.html",
        ),
        name="password_change_done",
    ),
    path("classes/", views.classes, name="classes"),
    path("classes/<uuid:class_id>/", views.class_detail, name="class-detail"),
    path("subjects/", views.subjects, name="subjects"),
    path("students/", views.students, name="students"),
    path("students/add/", views.student_add, name="student-add"),
    path(
        "classes/<uuid:class_id>/students/<uuid:enrolment_id>/transfer/",
        views.student_transfer,
        name="student-transfer",
    ),
    path("users/", views.users, name="users"),
    path("schools/<uuid:school_id>/classes/add/", views.class_edit, name="class-create"),
    path(
        "schools/<uuid:school_id>/classes/<uuid:class_id>/edit/",
        views.class_edit,
        name="class-edit",
    ),
    path("schools/<uuid:school_id>/subjects/add/", views.subject_edit, name="subject-create"),
    path(
        "schools/<uuid:school_id>/subjects/<uuid:subject_id>/edit/",
        views.subject_edit,
        name="subject-edit",
    ),
    path("schools/<uuid:school_id>/users/add/", views.user_create, name="user-create"),
    path("schools/<uuid:school_id>/users/<uuid:user_id>/", views.user_detail, name="user-detail"),
    path(
        "schools/<uuid:school_id>/users/<uuid:user_id>/delete/",
        views.user_delete,
        name="user-delete",
    ),
    path("schools/<uuid:school_id>/users/<uuid:user_id>/edit/", views.user_edit, name="user-edit"),
    path("classes/<uuid:class_id>/students/add/", views.student_edit, name="student-create"),
    path(
        "classes/<uuid:class_id>/students/<uuid:enrolment_id>/edit/",
        views.student_edit,
        name="student-edit",
    ),
]
