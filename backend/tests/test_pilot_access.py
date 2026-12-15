from django.conf import settings
from django.test import SimpleTestCase, override_settings
from django.urls import reverse


@override_settings(
    MIDDLEWARE=["config.pilot_access.RequirePilotIdentityMiddleware", *settings.MIDDLEWARE],
    PILOT_TAILSCALE_LOGINS={"tester@example.test"},
)
class PilotAccessTests(SimpleTestCase):
    def test_refuses_anonymous_or_unlisted_tailscale_identity(self):
        login_url = reverse("login")
        for login in ("", "other@example.test", "tester@example.test, other@example.test"):
            with self.subTest(login=login):
                response = self.client.get(login_url, headers={"Tailscale-User-Login": login})
                self.assertEqual(response.status_code, 403)
                self.assertEqual(response.headers["Cache-Control"], "no-store")

    def test_allowed_identity_still_needs_a_django_login(self):
        response = self.client.get(
            reverse("dashboard"), headers={"Tailscale-User-Login": "Tester@example.test"}
        )
        self.assertRedirects(response, "/login/?next=/", fetch_redirect_response=False)
