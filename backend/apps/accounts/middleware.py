from django.http import JsonResponse
from django.shortcuts import redirect
from django.utils.cache import add_never_cache_headers
from django.utils.deprecation import MiddlewareMixin


class RequirePasswordChangeMiddleware(MiddlewareMixin):
    def process_view(self, request, view_func, view_args, view_kwargs):
        user = request.user
        if not user.is_authenticated or not user.must_change_password:
            return None
        if request.resolver_match.url_name in {"password_change", "logout", "set_language"}:
            return None
        if request.path_info.startswith("/api/"):
            response = JsonResponse({"error": "password_change_required"}, status=403)
        else:
            response = redirect("password_change")
        add_never_cache_headers(response)
        return response
