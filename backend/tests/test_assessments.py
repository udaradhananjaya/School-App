from decimal import Decimal
from io import BytesIO, StringIO
from unittest.mock import patch

from apps.academics.models import ClassAssignment, Term
from apps.assessments.calculations import direct_percentage, display_percentage, mean_percentage
from apps.assessments.models import Assessment, GroupMark, StudentMark
from apps.audit.models import AuditEvent
from apps.students.models import SubjectEnrolment
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import Client, SimpleTestCase, TestCase
from django.urls import reverse
from openpyxl import load_workbook


class CalculationTests(SimpleTestCase):
    def test_decimal_percentage_preserves_precision_until_display(self):
        result = direct_percentage(Decimal("1"), Decimal("3"))
        self.assertGreater(len(str(result)), 25)
        self.assertEqual(display_percentage(result), Decimal("33.33"))
        self.assertEqual(mean_percentage([Decimal("0"), Decimal("6")], Decimal("6")), Decimal("50"))
        self.assertIsNone(mean_percentage([], Decimal("6")))
        for score, maximum in [("0", "0"), ("7", "6"), ("NaN", "6"), ("-1", "6")]:
            with self.assertRaises(ValueError):
                direct_percentage(Decimal(score), Decimal(maximum))


class DraftTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        with patch(
            "apps.academics.management.commands.seed_demo.getpass", return_value="demo-test-only"
        ):
            call_command("seed_demo", stdout=StringIO())
        cls.teacher = get_user_model().objects.get(username="demo-teacher")
        cls.individual = Assessment.objects.get(mode=Assessment.Mode.INDIVIDUAL)
        cls.group = Assessment.objects.get(mode=Assessment.Mode.GROUP)
        cls.individual_url = reverse("assessment", args=[cls.individual.pk])
        cls.group_url = reverse("assessment", args=[cls.group.pk])

    def setUp(self):
        self.client.force_login(self.teacher)

    def individual_post(self, *, revision=0, first=("scored", "0"), second=("absent", "")):
        roster = list(self.individual.participants.order_by("enrolment__student__display_id"))
        values = {"revision": revision}
        for row, (status, score) in zip(
            roster, [first, second] + [("missing", "")] * 38, strict=True
        ):
            values[f"status_{row.pk}"] = status
            values[f"score_{row.pk}"] = score
        return values

    def test_create_snapshots_eligible_students_and_category_is_independent(self):
        url = reverse("assessment-create", args=[self.individual.offering_id])
        data = {
            "term": Term.objects.get(year=self.individual.term.year, number=2).pk,
            "title": "Demo: Another group exercise",
            "criterion": "Synthetic example",
            "category": "summative",
            "mode": "group",
            "maximum": "15.2500",
        }
        response = self.client.post(url, data | {"maximum": "0"})
        self.assertEqual(response.status_code, 422)
        SubjectEnrolment.objects.filter(enrolment__student__display_id="DEMO-040").update(
            active=False
        )
        response = self.client.post(url, data)
        activity = Assessment.objects.get(title=data["title"])
        self.assertRedirects(response, reverse("assessment", args=[activity.pk]))
        self.assertEqual(activity.participants.count(), 39)
        self.assertEqual(self.individual.participants.count(), 40)
        self.assertEqual(activity.category, Assessment.Category.SUMMATIVE)
        self.assertEqual(activity.mode, Assessment.Mode.GROUP)

    def test_invalid_marks_and_forged_rows_roll_back_entire_batch(self):
        data = self.individual_post(second=("scored", "11"))
        response = self.client.post(self.individual_url, data)
        self.assertEqual(response.status_code, 422)
        self.assertContains(response, 'value="11"', status_code=422)
        valid = self.individual_post()
        self.assertEqual(
            self.client.post(
                self.individual_url,
                valid | {"score_fake": "1"},
            ).status_code,
            422,
        )
        self.assertEqual(StudentMark.objects.count(), 0)
        self.assertEqual(AuditEvent.objects.filter(action="draft_saved").count(), 0)

    def test_zero_missing_stale_retry_and_export(self):
        data = self.individual_post()
        self.assertEqual(self.client.post(self.individual_url, data).status_code, 302)
        self.assertEqual(self.client.post(self.individual_url, data).status_code, 409)
        self.assertEqual(
            self.client.post(
                self.individual_url,
                self.individual_post(revision=1),
            ).status_code,
            302,
        )
        audit = AuditEvent.objects.get(entity_id=self.individual.pk, action="draft_saved")
        self.assertEqual(audit.actor, self.teacher)
        self.assertEqual(len(audit.details["marks"]), 2)
        self.assertEqual(StudentMark.objects.get(status="scored").score, 0)
        self.assertIsNone(StudentMark.objects.get(status="absent").score)
        response = self.client.get(self.individual_url)
        self.assertContains(response, "2 of 40 recorded")
        self.assertContains(response, "0.00%")
        export = self.client.get(reverse("assessment-export", args=[self.individual.pk]))
        sheet = load_workbook(BytesIO(b"".join(export.streaming_content))).active
        self.assertIn("no-store", export["Cache-Control"])
        self.assertEqual(sheet["C10"].value, 0)
        self.assertEqual(sheet["D10"].value, 0)
        self.assertIsNone(sheet["C11"].value)
        self.assertEqual(sheet["B12"].value, "Missing")

    def test_group_membership_and_group_score_remain_separate(self):
        added = self.client.post(self.group_url, {"revision": 0, "group_name": "=1+1"})
        self.assertEqual(added.status_code, 302)
        group = self.group.groups.get()
        participant = self.group.participants.first()
        values = {
            "revision": 1,
            f"status_{group.pk}": "scored",
            f"score_{group.pk}": "7",
        }
        self.assertEqual(self.client.post(self.group_url, values).status_code, 422)
        self.assertEqual(
            self.client.post(
                self.group_url,
                values | {f"member_{participant.pk}": group.pk},
            ).status_code,
            302,
        )
        group.refresh_from_db()
        self.assertTrue(group.sealed)
        self.assertEqual(GroupMark.objects.get(group=group).score, 7)
        self.assertEqual(StudentMark.objects.count(), 0)
        student_outside_group = self.group.participants.exclude(pk=participant.pk).first()
        self.assertEqual(
            self.client.post(
                self.group_url,
                values
                | {
                    "revision": 2,
                    f"member_{student_outside_group.pk}": group.pk,
                },
            ).status_code,
            422,
        )
        export = self.client.get(reverse("assessment-export", args=[self.group.pk]))
        sheet = load_workbook(BytesIO(b"".join(export.streaming_content))).active
        self.assertEqual(sheet["A10"].value, "=1+1")
        self.assertEqual(sheet["A10"].data_type, "s")
        self.assertEqual(sheet["D10"].value, 70)

    def test_class_only_teacher_can_read_but_cannot_edit(self):
        colleague = get_user_model().objects.create_user(username="class-teacher")
        ClassAssignment.objects.create(
            user=colleague, school_class=self.individual.offering.school_class
        )
        self.client.force_login(colleague)
        self.assertContains(self.client.get(self.individual_url), "Provisional activity summary")
        self.assertEqual(
            self.client.post(self.individual_url, self.individual_post()).status_code, 404
        )
        self.assertEqual(
            self.client.get(
                reverse("assessment-create", args=[self.individual.offering_id]),
            ).status_code,
            404,
        )
        self.assertEqual(StudentMark.objects.count(), 0)

    def test_unassigned_user_cannot_read_export_or_write_guessed_assessment(self):
        stranger = get_user_model().objects.create_user(username="unassigned")
        self.client.force_login(stranger)
        self.assertEqual(self.client.get(self.individual_url).status_code, 404)
        self.assertEqual(
            self.client.get(
                reverse("assessment-export", args=[self.individual.pk]),
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(self.individual_url, self.individual_post()).status_code, 404
        )

    def test_draft_post_requires_csrf_token(self):
        browser = Client(enforce_csrf_checks=True)
        browser.force_login(self.teacher)
        self.assertEqual(browser.post(self.individual_url, self.individual_post()).status_code, 403)

    def test_sinhala_shell_and_controls(self):
        self.client.cookies["django_language"] = "si"
        response = self.client.get(self.individual_url)
        self.assertContains(response, 'lang="si"')
        self.assertContains(response, "ලකුණු ඇතුළත් කිරීම")
