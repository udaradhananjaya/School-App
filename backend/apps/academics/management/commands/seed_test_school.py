from random import Random

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from apps.academics.models import Grade, Offering, School, SchoolClass, Subject, TeachingMedium
from apps.accounts.models import SchoolRole
from apps.students.models import Enrolment, Student, SubjectEnrolment
from apps.workspace.services import transfer_enrolment

# Fictional schedules for testing, not approved Sri Lankan subject allocations.
CATALOGUE = {
    "mathematics": ("Mathematics", "ගණිතය"),
    "english": ("English", "ඉංග්‍රීසි"),
    "science": ("Science", "විද්‍යාව"),
    "geography": ("Geography", "භූගෝල විද්‍යාව"),
    "sinhala": ("Sinhala", "සිංහල"),
    "history": ("History", "ඉතිහාසය"),
    "civics": ("Civics", "පුරවැසි අධ්‍යාපනය"),
    "ict": ("ICT", "තොරතුරු හා සන්නිවේදන තාක්ෂණය"),
    "art": ("Art", "චිත්‍ර කලාව"),
    "health": ("Health", "සෞඛ්‍යය"),
    "economics": ("Economics", "ආර්ථික විද්‍යාව"),
    "business": ("Business Studies", "ව්‍යාපාර අධ්‍යයනය"),
}
CORE = ("mathematics", "english", "sinhala", "ict")
JUNIOR = ("science", "geography", "history", "civics", "art", "health")
SENIOR = (
    ("science", "geography"),
    ("science", "health"),
    ("economics", "business"),
    ("history", "geography", "art"),
)


class Command(BaseCommand):
    help = "Expand the existing local synthetic demo to Grades 6–13, with four sections each."

    @transaction.atomic
    def handle(self, *args, **options):
        if connection.vendor != "sqlite":
            raise CommandError("This fixture can only be used with the local SQLite database.")
        school = School.objects.filter(code="synthetic-demo").first()
        if school is None:
            raise CommandError("Seed the local synthetic demo first.")
        year = school.academicyear_set.filter(label="2027").first()
        principal = (
            SchoolRole.objects.filter(
                school=school, role=SchoolRole.Role.PRINCIPAL, user__is_active=True
            )
            .select_related("user")
            .first()
        )
        if year is None or principal is None:
            raise CommandError("The local demo requires year 2027 and an active demo principal.")
        media = TeachingMedium.objects.in_bulk(["en", "si"], field_name="code")
        if len(media) != 2:
            raise CommandError(
                "Apply migrations and seed the English and Sinhala teaching mediums."
            )

        subjects = self.seed_subjects(school)
        random = Random(2027)
        total = 0
        transfers = 0
        for level in range(6, 14):
            grade, _ = Grade.objects.get_or_create(school=school, level=level)
            classes = []
            targets = {}
            for index, section in enumerate("ABCD"):
                school_class, _ = SchoolClass.objects.get_or_create(
                    year=year,
                    grade=grade,
                    section=section,
                    defaults={"medium": media["en" if index < 2 else "si"]},
                )
                classes.append(school_class)
                targets[school_class.pk] = random.randint(20, 30)
                for key in CORE + (JUNIOR if level <= 11 else SENIOR[index]):
                    Offering.objects.get_or_create(school_class=school_class, subject=subjects[key])
            transfers += self.rebalance(classes, targets, principal.user)
            for school_class in classes:
                roster = school_class.enrolment_set.filter(active=True)
                self.fill_roster(school, school_class, targets[school_class.pk] - roster.count())
                SubjectEnrolment.objects.bulk_create(
                    [
                        SubjectEnrolment(enrolment=enrolment, offering=offering)
                        for offering in school_class.offering_set.all()
                        for enrolment in roster
                    ],
                    ignore_conflicts=True,
                )
                total += roster.count()
        self.stdout.write(
            self.style.SUCCESS(
                f"32 classes, {len(subjects)} subjects, {total} active students; "
                f"{transfers} existing enrolments transferred without deleting history."
            )
        )

    def seed_subjects(self, school):
        subjects = {}
        existing = list(school.subject_set.all())
        by_name = {row.name_en.casefold(): row for row in existing}
        missing = sum(name_en.casefold() not in by_name for name_en, _ in CATALOGUE.values())
        if len(existing) + missing != len(CATALOGUE):
            raise CommandError(
                "Cannot reach 12 fixture subjects without changing the existing catalogue."
            )
        for code, (name_en, name_si) in CATALOGUE.items():
            subjects[code] = by_name.get(name_en.casefold()) or Subject.objects.create(
                school=school, code=code, name_en=name_en, name_si=name_si
            )
        return subjects

    def rebalance(self, classes, targets, principal):
        transfers = 0
        counts = {row.pk: row.enrolment_set.filter(active=True).count() for row in classes}
        for source in classes:
            if counts[source.pk] <= 30:
                continue
            candidates = list(
                source.enrolment_set.filter(active=True, student__display_id__startswith="DEMO-")
                .select_related("student", "school_class__year")
                .order_by("-student__display_id")[: counts[source.pk] - targets[source.pk]]
            )
            if len(candidates) != counts[source.pk] - targets[source.pk]:
                raise CommandError(f"Not enough known demo students to rebalance {source.label}.")
            for enrolment in candidates:
                destination = next(
                    (row for row in classes if row != source and counts[row.pk] < targets[row.pk]),
                    None,
                )
                if destination is None:
                    raise CommandError(
                        f"No room to rebalance {source.label} without removing records."
                    )
                transfer_enrolment(principal, enrolment, destination)
                counts[destination.pk] += 1
                counts[source.pk] -= 1
                transfers += 1
        return transfers

    def fill_roster(self, school, school_class, missing):
        number = 0
        while missing > 0:
            number += 1
            student, created = Student.objects.get_or_create(
                school=school, display_id=f"TEST-2027-{school_class.label}-{number:02d}"
            )
            if created:
                Enrolment.objects.create(student=student, school_class=school_class)
                missing -= 1
