import uuid

from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.db.models.functions import Upper


class UUIDModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    class Meta:
        abstract = True


class School(UUIDModel):
    code = models.SlugField(unique=True)
    name = models.CharField(max_length=120)


class AcademicYear(UUIDModel):
    school = models.ForeignKey(School, on_delete=models.PROTECT)
    label = models.CharField(max_length=16)
    starts_on = models.DateField()
    ends_on = models.DateField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["school", "label"], name="school_year_unique"),
            models.CheckConstraint(condition=Q(ends_on__gte=F("starts_on")), name="year_dates"),
        ]


class Term(UUIDModel):
    year = models.ForeignKey(AcademicYear, on_delete=models.PROTECT)
    number = models.PositiveSmallIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["year", "number"], name="year_term_unique"),
            models.CheckConstraint(condition=Q(number__range=(1, 3)), name="term_range"),
        ]


class Grade(UUIDModel):
    school = models.ForeignKey(School, on_delete=models.PROTECT)
    level = models.PositiveSmallIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["school", "level"], name="school_grade_unique")
        ]


class TeachingMedium(UUIDModel):
    code = models.SlugField(unique=True)
    name_en = models.CharField(max_length=60)
    name_si = models.CharField(max_length=60)


class SchoolClass(UUIDModel):
    year = models.ForeignKey(AcademicYear, on_delete=models.PROTECT)
    grade = models.ForeignKey(Grade, on_delete=models.PROTECT)
    section = models.CharField(max_length=12)
    medium = models.ForeignKey(TeachingMedium, on_delete=models.PROTECT)

    @property
    def label(self):
        return f"{self.grade.level}{self.section}"

    def has_linked_records(self):
        return (
            self.offering_set.exists()
            or self.enrolment_set.exists()
            or self.classassignment_set.exists()
        )

    def save(self, *args, **kwargs):
        self.section = self.section.upper()
        return super().save(*args, **kwargs)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["year", "grade", "section"], name="year_grade_section_unique"
            ),
            models.CheckConstraint(
                condition=Q(section=Upper("section")), name="uppercase_class_section"
            ),
        ]


class Subject(UUIDModel):
    school = models.ForeignKey(School, on_delete=models.PROTECT)
    demo_seed_key = models.CharField(max_length=32, null=True, editable=False, unique=True)
    code = models.SlugField()
    name_en = models.CharField(max_length=80)
    name_si = models.CharField(max_length=80)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["school", "code"], name="school_subject_unique")
        ]


class Offering(UUIDModel):
    school_class = models.ForeignKey(SchoolClass, on_delete=models.PROTECT)
    subject = models.ForeignKey(Subject, on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["school_class", "subject"], name="offering_unique")
        ]


class ClassAssignment(UUIDModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    school_class = models.ForeignKey(SchoolClass, on_delete=models.PROTECT)
    active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["school_class"], condition=Q(active=True), name="active_class_teacher"
            )
        ]


class SubjectAssignment(UUIDModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    offering = models.ForeignKey(Offering, on_delete=models.PROTECT)
    active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "offering"], name="subject_assignment_unique")
        ]
