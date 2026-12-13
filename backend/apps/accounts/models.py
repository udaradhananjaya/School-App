import uuid

from django.contrib.auth.models import AbstractUser
from django.core.validators import RegexValidator
from django.db import models
from django.utils.translation import gettext_lazy as _


class User(AbstractUser):
    class Theme(models.TextChoices):
        SYSTEM = "system", _("Follow device")
        LIGHT = "light", _("Light")
        DARK = "dark", _("Dark")

    class Accent(models.TextChoices):
        DEFAULT = "default", _("Theme default (green in light, red in dark)")
        RED = "red", _("Red")
        GREEN = "green", _("Green")
        BLUE = "blue", _("Blue")
        PURPLE = "purple", _("Purple")
        TEAL = "teal", _("Teal")
        ORANGE = "orange", _("Orange")
        PINK = "pink", _("Pink")
        INDIGO = "indigo", _("Indigo")
        AMBER = "amber", _("Amber")
        SLATE = "slate", _("Slate")

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    must_change_password = models.BooleanField(default=False)
    profile_setup_pending = models.BooleanField(default=True)
    address = models.CharField(max_length=300, blank=True)
    phone_number = models.CharField(
        max_length=30,
        blank=True,
        validators=[
            RegexValidator(r"^\+?[0-9][0-9 ().-]{5,29}\Z", _("Enter a valid phone number."))
        ],
    )
    staff_id_number = models.CharField(max_length=40, blank=True)
    deleted_at = models.DateTimeField(null=True, blank=True)
    theme_preference = models.CharField(max_length=6, choices=Theme, default=Theme.SYSTEM)
    accent_preference = models.CharField(max_length=7, choices=Accent, default=Accent.DEFAULT)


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
