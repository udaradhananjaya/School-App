from django.db import models
from django.db.models import Q

from apps.academics.models import Offering, School, SchoolClass, UUIDModel


class Student(UUIDModel):
    school = models.ForeignKey(School, on_delete=models.PROTECT)
    display_id = models.CharField(max_length=32)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["school", "display_id"], name="student_display_unique")
        ]


class Enrolment(UUIDModel):
    student = models.ForeignKey(Student, on_delete=models.PROTECT)
    school_class = models.ForeignKey(SchoolClass, on_delete=models.PROTECT)
    active = models.BooleanField(default=True)
    previous_enrolment = models.OneToOneField(
        "self", null=True, blank=True, on_delete=models.PROTECT, related_name="next_enrolment"
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["student", "school_class"],
                condition=Q(active=True),
                name="active_class_enrolment_unique",
            )
        ]


class SubjectEnrolment(UUIDModel):
    enrolment = models.ForeignKey(Enrolment, on_delete=models.PROTECT)
    offering = models.ForeignKey(Offering, on_delete=models.PROTECT)
    active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["enrolment", "offering"], name="subject_enrolment_unique"
            )
        ]
