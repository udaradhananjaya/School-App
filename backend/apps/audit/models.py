from django.conf import settings
from django.db import models

from apps.academics.models import School, UUIDModel


class AuditEvent(UUIDModel):
    school = models.ForeignKey(School, on_delete=models.PROTECT, null=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True)
    entity_id = models.UUIDField(null=True)
    action = models.CharField(max_length=32)
    details = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    route = models.CharField(max_length=80, blank=True)
    method = models.CharField(max_length=16, blank=True)
    status_code = models.PositiveSmallIntegerField(null=True)

    class Meta:
        indexes = [
            models.Index(fields=["entity_id", "created_at"]),
            models.Index(fields=["school", "-created_at"]),
        ]
