from datetime import date
from decimal import Decimal
from getpass import getpass

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.academics.models import (
    AcademicYear,
    Grade,
    Offering,
    School,
    SchoolClass,
    Subject,
    SubjectAssignment,
    TeachingMedium,
    Term,
)
from apps.accounts.models import SchoolRole
from apps.assessments.models import Assessment
from apps.assessments.services import create_assessment
from apps.students.models import Enrolment, Student, SubjectEnrolment


class Command(BaseCommand):
    help = "Seed the synthetic school; keep existing credentials and drafts."

    def add_arguments(self, parser):
        parser.add_argument(
            "--with-admin", action="store_true", help="Create demo-admin as a school principal."
        )

    def handle(self, **options):
        user_model = get_user_model()
        usernames = ["demo-teacher", "demo-admin"] if options["with_admin"] else ["demo-teacher"]
        passwords = {}
        for username in usernames:
            if user_model.objects.filter(username=username).exists():
                continue
            passwords[username] = getpass(
                f"New local {username} password (minimum 12 characters): "
            )
            if len(passwords[username]) < 12:
                raise CommandError("Use a password of at least 12 characters.")
        with transaction.atomic():
            user, created = user_model.objects.get_or_create(username="demo-teacher")
            if created:
                user.set_password(passwords[user.username])
                user.save(update_fields=["password"])
            school, _ = School.objects.get_or_create(
                code="synthetic-demo",
                defaults={
                    "name": "Synthetic demonstration school",
                },
            )
            SchoolRole.objects.get_or_create(user=user, school=school, role=SchoolRole.Role.MEMBER)
            if options["with_admin"]:
                principal, created = user_model.objects.get_or_create(username="demo-admin")
                if created:
                    principal.set_password(passwords[principal.username])
                    principal.save(update_fields=["password"])
                    SchoolRole.objects.create(
                        user=principal, school=school, role=SchoolRole.Role.PRINCIPAL
                    )
                elif not SchoolRole.objects.filter(
                    user=principal,
                    school=school,
                    role=SchoolRole.Role.PRINCIPAL,
                ).exists():
                    raise CommandError(
                        "The demo-admin login already exists without the demo principal role."
                    )
            year, _ = AcademicYear.objects.get_or_create(
                school=school,
                label="2027",
                defaults={
                    "starts_on": date(2027, 1, 1),
                    "ends_on": date(2027, 12, 31),
                },
            )
            for number in range(1, 4):
                Term.objects.get_or_create(year=year, number=number)
            grade, _ = Grade.objects.get_or_create(school=school, level=6)
            medium, _ = TeachingMedium.objects.get_or_create(
                code="en",
                defaults={
                    "name_en": "English",
                    "name_si": "ඉංග්‍රීසි",
                },
            )
            school_class, _ = SchoolClass.objects.get_or_create(
                year=year, grade=grade, section="A", defaults={"medium": medium}
            )
            subject, _ = Subject.objects.get_or_create(
                school=school,
                demo_seed_key="grade6-mathematics",
                defaults={
                    "code": "mathematics",
                    "name_en": "Mathematics",
                    "name_si": "ගණිතය",
                },
            )
            offering, _ = Offering.objects.get_or_create(school_class=school_class, subject=subject)
            SubjectAssignment.objects.get_or_create(user=user, offering=offering)
            for number in range(1, 41):
                student, _ = Student.objects.get_or_create(
                    school=school, display_id=f"DEMO-{number:03}"
                )
                enrolment = Enrolment.objects.filter(
                    student=student, school_class=school_class
                ).first()
                if enrolment is None:
                    enrolment = Enrolment.objects.create(student=student, school_class=school_class)
                SubjectEnrolment.objects.get_or_create(enrolment=enrolment, offering=offering)
            term = Term.objects.get(year=year, number=1)
            if SubjectAssignment.objects.filter(user=user, offering=offering, active=True).exists():
                for mode, title in [
                    (Assessment.Mode.INDIVIDUAL, "Demo: Individual exercise"),
                    (Assessment.Mode.GROUP, "Demo: Group exercise"),
                ]:
                    if not Assessment.objects.filter(
                        offering=offering, term=term, title=title
                    ).exists():
                        create_assessment(
                            user,
                            offering,
                            term=term,
                            title=title,
                            mode=mode,
                            category=Assessment.Category.FORMATIVE,
                            maximum=Decimal("10"),
                            criterion="Synthetic example criterion",
                        )
        self.stdout.write(self.style.SUCCESS("Synthetic Grade 6A Mathematics demo is ready."))
