from django.conf import settings
from django.http import HttpResponseForbidden


class RequirePilotIdentityMiddleware:
    """Restrict the pilot before rendering any page or serving static files."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        login = request.headers.get("Tailscale-User-Login", "").casefold()
        if login not in settings.PILOT_TAILSCALE_LOGINS:
            return HttpResponseForbidden(
                "This pilot is limited to authorised Tailscale accounts.",
                headers={"Cache-Control": "no-store"},
            )
        return self.get_response(request)
