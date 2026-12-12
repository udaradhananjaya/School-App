from django.conf import settings
from django.db import models

from apps.academics.models import School, UUIDModel


class AuditEvent(UUIDModel):
    school = models.ForeignKey(School, on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    entity_id = models.UUIDField()
    action = models.CharField(max_length=32)
    details = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["entity_id", "created_at"])]
