import os

from django.core.exceptions import ImproperlyConfigured

from .settings import *  # noqa: F403
from .settings import MIDDLEWARE as BASE_MIDDLEWARE

SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]
if not os.environ.get("DB_NAME"):
    raise ImproperlyConfigured("Pilot deployment requires PostgreSQL.")

ALLOWED_HOSTS = [os.environ["SCHOOL_PILOT_HOST"]]
PILOT_TAILSCALE_LOGINS = frozenset(
    login.strip().casefold()
    for login in os.environ["SCHOOL_PILOT_LOGINS"].split(",")
    if login.strip()
)
if not PILOT_TAILSCALE_LOGINS:
    raise ImproperlyConfigured("Pilot deployment requires an explicit Tailscale allowlist.")

MIDDLEWARE = [
    "config.pilot_access.RequirePilotIdentityMiddleware",
    BASE_MIDDLEWARE[0],
    "whitenoise.middleware.WhiteNoiseMiddleware",
    *BASE_MIDDLEWARE[1:],
]

# Trust these headers only behind HTTPS Tailscale Serve, with no direct network ingress.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = 3600
# Limit HSTS to the pilot hostname; do not opt its subdomains into HSTS or preload.
SILENCED_SYSTEM_CHECKS = ["security.W005", "security.W021"]
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
