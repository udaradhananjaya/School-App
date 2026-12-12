import uuid

from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)


class SchoolRole(models.Model):
    class Role(models.TextChoices):
        PRINCIPAL = "principal", "Principal"
        MEMBER = "member", "School staff member"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.PROTECT)
    school = models.ForeignKey("academics.School", on_delete=models.PROTECT)
    role = models.CharField(max_length=20, choices=Role)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "school", "role"], name="school_role_unique")
        ]
