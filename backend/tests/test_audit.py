from datetime import date
from io import StringIO
from unittest.mock import patch
from uuid import uuid4

from apps.academics.models import Offering, School
from apps.accounts.models import SchoolRole
from apps.audit.models import AuditEvent
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone


class ActivityLogTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        with patch(
            "apps.academics.management.commands.seed_demo.getpass",
            return_value="audit-fixture-123",
        ):
            call_command("seed_demo", with_admin=True, stdout=StringIO())
        cls.principal = get_user_model().objects.get(username="demo-admin")
        cls.teacher = get_user_model().objects.get(username="demo-teacher")
        cls.school = School.objects.get()
        cls.other_school = School.objects.create(code="other-school", name="Other school")
        cls.offering = Offering.objects.get()

    def test_records_authentication_reads_mutations_and_errors_without_request_values(self):
        browser = Client()
        browser.post(
            reverse("login"), {"username": self.teacher.username, "password": "wrong-secret"}
        )
        self.assertTrue(
            AuditEvent.objects.filter(
                actor=None,
                school=None,
                action="sign_in_failed",
                details={},
            ).exists()
        )
        browser.post(
            reverse("login"), {"username": self.teacher.username, "password": "audit-fixture-123"}
        )
        browser.get(reverse("api-roster", args=[self.offering.pk]), {"q": "do-not-log-this"})
        browser.post(
            reverse("preferences"), {"theme_preference": "dark", "accent_preference": "blue"}
        )
        browser.get(reverse("api-roster", args=[uuid4()]))
        browser.post(reverse("logout"))
        events = AuditEvent.objects.filter(actor=self.teacher, school=self.school)
        self.assertTrue(events.filter(action="sign_in", method="POST").exists())
        self.assertTrue(events.filter(action="sign_out", method="POST").exists())
        self.assertTrue(
            events.filter(route="api-roster", entity_id=self.offering.pk, status_code=200).exists()
        )
        self.assertTrue(events.filter(route="api-roster", entity_id=None, status_code=404).exists())
        self.assertTrue(events.filter(route="preferences", method="POST", status_code=302).exists())
        self.assertFalse(events.exclude(method="").exclude(details={}).exists())

    def test_only_principal_can_see_logs_and_search_within_school(self):
        other_principal = get_user_model().objects.create_user(username="foreign-principal")
        SchoolRole.objects.create(
            user=other_principal, school=self.other_school, role=SchoolRole.Role.PRINCIPAL
        )
        own_event = AuditEvent.objects.create(
            school=self.school,
            actor=self.teacher,
            action="draft_saved",
            entity_id=uuid4(),
        )
        AuditEvent.objects.create(
            school=self.other_school, actor=other_principal, action="draft_saved"
        )
        url = reverse("activity-log")
        self.assertEqual(self.client.get(url).status_code, 302)
        self.client.force_login(self.teacher)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.force_login(self.principal)
        response = self.client.get(
            url,
            {
                "q": str(own_event.entity_id),
                "kind": "change",
                "after": timezone.localdate().isoformat(),
            },
        )
        self.assertContains(response, "Draft saved")
        self.assertNotContains(response, "foreign-principal")
        self.assertIn("no-store", response["Cache-Control"])
        response = self.client.get(url, {"q": "foreign-principal"})
        self.assertContains(response, "No matching events.")
        response = self.client.get(url, {"before": date(2000, 1, 1).isoformat()})
        self.assertContains(response, "No matching events.")
        self.assertTrue(
            AuditEvent.objects.filter(
                school=self.school, actor=self.principal, route="activity-log"
            ).exists()
        )

    def test_log_describes_historical_requests_and_keeps_technical_details_available(self):
        self.client.force_login(self.principal)
        detail = reverse("user-detail", args=[self.school.pk, self.teacher.pk])
        self.assertEqual(self.client.get(detail).status_code, 200)
        response = self.client.get(reverse("activity-log"), {"q": "staff profile"})
        self.assertContains(response, "Viewed staff profile")
        self.assertContains(response, self.teacher.username)
        self.assertContains(response, "Completed")
        self.assertContains(response, "GET user-detail · 200")
        self.assertContains(response, str(self.teacher.pk))
        self.assertContains(response, "Technical details")

    def test_object_event_does_not_cross_schools_for_staff_with_multiple_roles(self):
        SchoolRole.objects.create(
            user=self.teacher, school=self.other_school, role=SchoolRole.Role.MEMBER
        )
        self.client.force_login(self.teacher)
        self.assertEqual(
            self.client.get(reverse("offering", args=[self.offering.pk])).status_code, 200
        )
        events = AuditEvent.objects.filter(actor=self.teacher, route="offering")
        self.assertEqual(
            list(events.values_list("school_id", "entity_id")), [(self.school.pk, self.offering.pk)]
        )
