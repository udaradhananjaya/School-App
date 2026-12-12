from io import StringIO
from unittest.mock import patch

from apps.academics.models import (
    ClassAssignment,
    Offering,
    School,
    SchoolClass,
    Subject,
    SubjectAssignment,
)
from apps.accounts.models import SchoolRole
from apps.assessments.models import Assessment
from apps.audit.models import AuditEvent
from apps.students.models import Enrolment
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import Client, TestCase
from django.urls import reverse


class WorkspaceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        with patch(
            "apps.academics.management.commands.seed_demo.getpass",
            return_value="fixture-pass-319",
        ):
            call_command("seed_demo", with_admin=True, stdout=StringIO())
        cls.principal = get_user_model().objects.get(username="demo-admin")
        cls.teacher = get_user_model().objects.get(username="demo-teacher")
        cls.school = School.objects.get()
        cls.school_class = SchoolClass.objects.get()
        cls.offering = Offering.objects.get()
        cls.other_school = School.objects.create(code="another", name="Another school")
        cls.foreign_subject = Subject.objects.create(
            school=cls.other_school,
            code="foreign",
            name_en="Other",
            name_si="වෙනත්",
        )

    def setUp(self):
        self.client.force_login(self.principal)

    def test_dashboard_navigation_and_profile_do_not_change_security_fields(self):
        response = self.client.get(reverse("dashboard"))
        self.assertContains(response, 'aria-current="page">Dashboard')
        self.assertContains(response, reverse("class-detail", args=[self.school_class.pk]))
        self.assertContains(response, reverse("users"))
        self.assertContains(response, "data-theme-toggle")
        self.assertRedirects(
            self.client.post(
                reverse("profile"),
                {
                    "first_name": "Demo",
                    "last_name": "Principal",
                    "username": "changed",
                    "is_superuser": "on",
                    "is_staff": "on",
                },
            ),
            reverse("profile") + "?saved=1",
        )
        self.principal.refresh_from_db()
        self.assertEqual(self.principal.get_full_name(), "Demo Principal")
        self.assertEqual(self.principal.username, "demo-admin")
        self.assertFalse(self.principal.is_superuser or self.principal.is_staff)
        self.assertIn("no-store", response["Cache-Control"])

    def test_self_password_change_keeps_the_session(self):
        response = self.client.post(
            reverse("password_change"),
            {
                "old_password": "fixture-pass-319",
                "new_password1": "replacement-901-test",
                "new_password2": "replacement-901-test",
            },
        )
        self.assertRedirects(response, reverse("password_change_done"))
        self.principal.refresh_from_db()
        self.assertTrue(self.principal.check_password("replacement-901-test"))
        self.assertEqual(self.client.get(reverse("profile")).status_code, 200)

    def test_subject_creation_class_creation_and_scope(self):
        add_subject = reverse("subject-create", args=[self.school.pk])
        payload = {"code": "practice", "name_en": "Practice", "name_si": "පුහුණුව"}
        self.assertEqual(self.client.post(add_subject, payload).status_code, 302)
        self.assertEqual(self.client.post(add_subject, payload).status_code, 422)
        subject = Subject.objects.get(code="practice")
        self.assertEqual(
            self.client.post(
                reverse("subject-edit", args=[self.school.pk, subject.pk]),
                payload | {"code": "not-changed", "name_en": "Updated practice"},
            ).status_code,
            302,
        )
        subject.refresh_from_db()
        self.assertEqual(subject.code, "practice")
        self.assertEqual(subject.name_en, "Updated practice")
        self.assertEqual(
            self.client.get(
                reverse("subject-edit", args=[self.school.pk, self.foreign_subject.pk]),
            ).status_code,
            404,
        )
        add_class = reverse("class-create", args=[self.school.pk])
        values = {
            "year": self.school_class.year_id,
            "grade": self.school_class.grade_id,
            "section": "B",
            "medium": self.school_class.medium_id,
        }
        response = self.client.post(add_class, values | {"subjects": [self.foreign_subject.pk]})
        self.assertEqual(response.status_code, 422)
        self.assertFalse(SchoolClass.objects.filter(section="B").exists())
        response = self.client.post(add_class, values | {"subjects": [subject.pk]})
        self.assertEqual(response.status_code, 302)
        school_class = SchoolClass.objects.get(section="B")
        self.assertTrue(
            Offering.objects.filter(school_class=school_class, subject=subject).exists()
        )
        edit = reverse("class-edit", args=[self.school.pk, school_class.pk])
        self.assertEqual(self.client.post(edit, values | {"section": "C"}).status_code, 302)
        self.assertTrue(
            Offering.objects.filter(school_class=school_class, subject=subject).exists()
        )

    def test_student_create_search_withdraw_and_preserve_activity_snapshots(self):
        create = reverse("student-create", args=[self.school_class.pk])
        payload = {"display_id": "DEMO-041", "subjects": [self.offering.pk]}
        self.assertEqual(
            self.client.post(create, payload | {"display_id": "Real Name"}).status_code, 422
        )
        self.assertEqual(self.client.post(create, payload).status_code, 302)
        self.assertEqual(self.client.post(create, payload).status_code, 422)
        enrolment = Enrolment.objects.get(student__display_id="DEMO-041")
        self.assertTrue(enrolment.subjectenrolment_set.get().active)
        self.assertContains(self.client.get(reverse("students"), {"q": "DEMO-041"}), "DEMO-041")
        self.assertNotContains(self.client.get(reverse("students"), {"q": "DEMO-041"}), "DEMO-040")
        existing = Enrolment.objects.get(student__display_id="DEMO-001")
        edit = reverse("student-edit", args=[self.school_class.pk, existing.pk])
        self.assertEqual(self.client.post(edit, {"withdraw": "on"}).status_code, 302)
        existing.refresh_from_db()
        self.assertFalse(existing.active)
        self.assertFalse(existing.subjectenrolment_set.get().active)
        self.assertEqual(
            Assessment.objects.get(mode="individual")
            .participants.filter(
                enrolment=existing,
            )
            .count(),
            1,
        )
        self.assertEqual(self.client.post(edit, {}).status_code, 404)

    def test_scope_and_csrf_for_management_routes(self):
        self.client.force_login(self.teacher)
        for name, args in [
            ("users", []),
            ("students", []),
            ("student-create", [self.school_class.pk]),
            ("subject-create", [self.school.pk]),
            ("class-create", [self.school.pk]),
        ]:
            self.assertEqual(self.client.get(reverse(name, args=args)).status_code, 404)
        ClassAssignment.objects.create(user=self.teacher, school_class=self.school_class)
        self.assertEqual(self.client.get(reverse("students")).status_code, 200)
        other_class = SchoolClass.objects.create(
            year=self.school_class.year,
            grade=self.school_class.grade,
            medium=self.school_class.medium,
            section="B",
        )
        self.assertEqual(
            self.client.get(reverse("student-create", args=[other_class.pk])).status_code, 404
        )
        browser = Client(enforce_csrf_checks=True)
        browser.force_login(self.principal)
        self.assertEqual(browser.post(reverse("profile"), {"first_name": "Test"}).status_code, 403)

    def test_admin_creates_assigns_and_disables_unprivileged_staff(self):
        new_user = reverse("user-create", args=[self.school.pk])
        response = self.client.post(
            new_user,
            {
                "username": "demo-new",
                "password1": "fiction-test-001",
                "password2": "fiction-test-001",
                "is_superuser": "on",
            },
        )
        self.assertEqual(response.status_code, 302)
        teacher = get_user_model().objects.get(username="demo-new")
        self.assertFalse(teacher.is_superuser)
        self.assertTrue(teacher.check_password("fiction-test-001"))
        edit = reverse("user-edit", args=[self.school.pk, teacher.pk])
        assignments = {"classes": [self.school_class.pk], "offerings": [self.offering.pk]}
        self.assertEqual(self.client.post(edit, assignments | {"active": "on"}).status_code, 302)
        self.assertTrue(SubjectAssignment.objects.get(user=teacher, offering=self.offering).active)
        self.assertTrue(
            ClassAssignment.objects.get(user=teacher, school_class=self.school_class).active
        )
        self.assertEqual(
            self.client.get(
                reverse("user-edit", args=[self.school.pk, self.principal.pk])
            ).status_code,
            404,
        )
        self.assertEqual(self.client.post(edit, assignments).status_code, 302)
        teacher.refresh_from_db()
        self.assertFalse(teacher.is_active)
        self.assertFalse(self.client.login(username=teacher.username, password="fiction-test-001"))
        self.assertEqual(
            AuditEvent.objects.filter(entity_id=teacher.pk, action="staff_access_saved").count(), 2
        )

    def test_admin_cannot_globally_disable_a_staff_member_of_another_school(self):
        SchoolRole.objects.create(
            user=self.teacher, school=self.other_school, role=SchoolRole.Role.MEMBER
        )
        edit = reverse("user-edit", args=[self.school.pk, self.teacher.pk])
        self.assertEqual(self.client.post(edit, {}).status_code, 302)
        self.teacher.refresh_from_db()
        self.assertTrue(self.teacher.is_active)
