from io import StringIO
from unittest.mock import patch

from apps.academics.models import Offering, School, Subject, SubjectAssignment, Term
from apps.academics.selectors import visible_offerings
from apps.accounts.models import SchoolRole
from apps.students.models import SubjectEnrolment
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse


class FoundationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        with patch(
            "apps.academics.management.commands.seed_demo.getpass", return_value="demo-test-only"
        ):
            call_command("seed_demo", stdout=StringIO())
        cls.teacher = get_user_model().objects.get(username="demo-teacher")
        cls.other = get_user_model().objects.create_superuser(username="unassigned")
        cls.offering = Offering.objects.get()
        cls.roster_url = reverse("api-roster", args=[cls.offering.pk])

    def test_login_and_roster(self):
        self.assertEqual(self.client.get(self.roster_url).status_code, 401)
        response = self.client.post(
            reverse("login"),
            {
                "username": "demo-teacher",
                "password": "demo-test-only",
            },
        )
        self.assertRedirects(response, reverse("dashboard"))
        roster = self.client.get(self.roster_url)
        self.assertEqual(len(roster.json()["roster"]), 40)
        self.assertIn("no-store", roster["Cache-Control"])

    def test_unassigned_superuser_does_not_receive_academic_access(self):
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(reverse("api-classes")).json()["classes"], [])
        self.assertEqual(self.client.get(self.roster_url).status_code, 404)

    def test_cross_subject_and_inconsistent_school_are_hidden(self):
        school = self.offering.subject.school
        other = School.objects.create(code="other", name="Other")
        for owner in [school, other]:
            subject = Subject.objects.create(school=owner, code="art", name_en="Art", name_si="Art")
            offering = Offering.objects.create(
                school_class=self.offering.school_class, subject=subject
            )
            if owner == other:
                SubjectAssignment.objects.create(user=self.teacher, offering=offering)
        self.assertEqual(list(visible_offerings(self.teacher, write=True)), [self.offering])

    def test_seed_repeat_keeps_fixture_and_password(self):
        password_hash = self.teacher.password
        call_command("seed_demo", stdout=StringIO())
        self.teacher.refresh_from_db()
        self.assertEqual(self.teacher.password, password_hash)
        self.assertEqual(Term.objects.count(), 3)
        self.assertEqual(SubjectEnrolment.objects.count(), 40)

    def test_principal_scope_and_inactive_assignment(self):
        another_school = School.objects.create(code="different", name="Different school")
        SchoolRole.objects.create(
            user=self.other,
            school=another_school,
            role=SchoolRole.Role.PRINCIPAL,
        )
        self.assertFalse(visible_offerings(self.other).exists())
        SchoolRole.objects.create(
            user=self.other,
            school=self.offering.subject.school,
            role=SchoolRole.Role.PRINCIPAL,
        )
        self.assertEqual(list(visible_offerings(self.other)), [self.offering])
        self.assertFalse(visible_offerings(self.other, write=True).exists())
        SubjectAssignment.objects.filter(user=self.teacher).update(active=False)
        self.assertFalse(visible_offerings(self.teacher).exists())
