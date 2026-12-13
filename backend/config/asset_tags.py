from hashlib import sha256
from pathlib import Path

from django import template
from django.contrib.staticfiles.finders import find
from django.templatetags.static import static

register = template.Library()


@register.simple_tag
def versioned_static(name):
    url = static(name)
    source = find(name)
    if source:
        version = sha256(Path(source).read_bytes()).hexdigest()[:16]
        return f"{url}?v={version}"
    return url
