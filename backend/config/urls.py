from apps.academics import views
from apps.accounts.views import StaffLoginView
from apps.assessments import views as assessment_views
from apps.audit.views import activity_log
from django.contrib.auth import views as auth
from django.urls import include, path

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("login/", StaffLoginView.as_view(), name="login"),
    path("logout/", auth.LogoutView.as_view(), name="logout"),
    path("language/", include("django.conf.urls.i18n")),
    path("audit/", activity_log, name="activity-log"),
    path("", include("apps.workspace.urls")),
    path("offerings/<uuid:offering_id>/", views.offering_detail, name="offering"),
    path("offerings/<uuid:offering_id>/new/", assessment_views.create, name="assessment-create"),
    path("assessments/<uuid:assessment_id>/", assessment_views.detail, name="assessment"),
    path(
        "assessments/<uuid:assessment_id>/export/",
        assessment_views.export,
        name="assessment-export",
    ),
    path("api/v1/me/", views.me, name="api-me"),
    path("api/v1/classes/", views.classes, name="api-classes"),
    path("api/v1/class-subjects/<uuid:offering_id>/roster/", views.roster, name="api-roster"),
]
