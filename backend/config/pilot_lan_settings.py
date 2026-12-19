import os
from ipaddress import IPv4Address

from .pilot_settings import *  # noqa: F403
from .pilot_settings import MIDDLEWARE as TAILSCALE_MIDDLEWARE

ALLOWED_HOSTS = [str(IPv4Address(os.environ["SCHOOL_PILOT_LAN_IP"]))]
# Only the LAN proxy can reach this app instance. Django sign-in is still required.
MIDDLEWARE = [
    middleware
    for middleware in TAILSCALE_MIDDLEWARE
    if middleware != "config.pilot_access.RequirePilotIdentityMiddleware"
]
