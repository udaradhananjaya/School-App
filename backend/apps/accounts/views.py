from django.contrib.auth.views import LoginView, PasswordChangeView
from django.urls import reverse


class StaffLoginView(LoginView):
    def get_success_url(self):
        if self.request.user.must_change_password:
            return reverse("password_change")
        if self.request.user.profile_setup_pending:
            return reverse("profile")
        return super().get_success_url()


class StaffPasswordChangeView(PasswordChangeView):
    def get_success_url(self):
        if self.request.user.profile_setup_pending:
            return reverse("profile")
        return super().get_success_url()
