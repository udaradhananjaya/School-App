from django.contrib.auth import views as auth
from django.urls import path, reverse_lazy

from . import views

urlpatterns = [
    path("profile/", views.profile, name="profile"),
    path(
        "profile/password/",
        auth.PasswordChangeView.as_view(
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
    path("schools/<uuid:school_id>/users/<uuid:user_id>/edit/", views.user_edit, name="user-edit"),
    path("classes/<uuid:class_id>/students/add/", views.student_edit, name="student-create"),
    path(
        "classes/<uuid:class_id>/students/<uuid:enrolment_id>/edit/",
        views.student_edit,
        name="student-edit",
    ),
]
