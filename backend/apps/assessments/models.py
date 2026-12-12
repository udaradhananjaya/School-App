from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from apps.academics.models import Offering, Term, UUIDModel
from apps.students.models import Enrolment


class Assessment(UUIDModel):
    class Category(models.TextChoices):
        FORMATIVE = "formative", _("Formative")
        SUMMATIVE = "summative", _("Summative")

    class Mode(models.TextChoices):
        INDIVIDUAL = "individual", _("Individual")
        GROUP = "group", _("Group")

    offering = models.ForeignKey(Offering, on_delete=models.PROTECT)
    term = models.ForeignKey(Term, on_delete=models.PROTECT)
    teacher = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    title = models.CharField(max_length=100)
    criterion = models.CharField(max_length=100)
    maximum = models.DecimalField(max_digits=12, decimal_places=4)
    category = models.CharField(max_length=12, choices=Category)
    mode = models.CharField(max_length=10, choices=Mode)
    revision = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(maximum__gt=0), name="assessment_positive_max"),
            models.UniqueConstraint(
                fields=["offering", "term", "title"], name="assessment_title_per_term"
            ),
        ]


class StudentGroup(UUIDModel):
    assessment = models.ForeignKey(Assessment, on_delete=models.PROTECT, related_name="groups")
    name = models.CharField(max_length=60)
    sealed = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["assessment", "name"], name="assessment_group_name")
        ]


class Participant(UUIDModel):
    assessment = models.ForeignKey(
        Assessment, on_delete=models.PROTECT, related_name="participants"
    )
    enrolment = models.ForeignKey(Enrolment, on_delete=models.PROTECT)
    group = models.ForeignKey(StudentGroup, null=True, blank=True, on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["assessment", "enrolment"], name="assessment_participant_unique"
            )
        ]


class MarkStatus(models.TextChoices):
    MISSING = "missing", _("Missing")
    SCORED = "scored", _("Scored")
    ABSENT = "absent", _("Absent")
    EXEMPT = "exempt", _("Exempt")
    NOT_APPLICABLE = "not_applicable", _("Not applicable")


class Mark(UUIDModel):
    status = models.CharField(max_length=16, choices=MarkStatus, default=MarkStatus.MISSING)
    score = models.DecimalField(max_digits=12, decimal_places=4, null=True, blank=True)

    class Meta:
        abstract = True
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(status=MarkStatus.SCORED, score__isnull=False, score__gte=0)
                    | Q(
                        status__in=[
                            MarkStatus.MISSING,
                            MarkStatus.ABSENT,
                            MarkStatus.EXEMPT,
                            MarkStatus.NOT_APPLICABLE,
                        ],
                        score__isnull=True,
                    )
                ),
                name="%(class)s_status_score",
            )
        ]


class StudentMark(Mark):
    participant = models.OneToOneField(Participant, on_delete=models.PROTECT, related_name="mark")


class GroupMark(Mark):
    group = models.OneToOneField(StudentGroup, on_delete=models.PROTECT, related_name="mark")
