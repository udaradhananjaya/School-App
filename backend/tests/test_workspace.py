from io import StringIO
from unittest.mock import patch

from apps.academics.models import (
    AcademicYear,
    ClassAssignment,
    Offering,
    School,
    SchoolClass,
    Subject,
    SubjectAssignment,
    TeachingMedium,
)
from apps.accounts.models import SchoolRole
from apps.assessments.models import Assessment, StudentMark
from apps.audit.models import AuditEvent
from apps.students.models import Enrolment
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone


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

    def test_dashboard_identifies_only_the_viewers_active_primary_classes(self):
        primary_classes = [
            SchoolClass.objects.create(
                year=self.school_class.year,
                grade=self.school_class.grade,
                section=section,
                medium=self.school_class.medium,
            )
            for section in ("B", "C")
        ]
        for school_class in primary_classes:
            ClassAssignment.objects.create(user=self.teacher, school_class=school_class)
        ClassAssignment.objects.create(
            user=self.teacher, school_class=self.school_class, active=False
        )
        assigned = Offering.objects.create(
            school_class=primary_classes[0], subject=self.offering.subject
        )
        SubjectAssignment.objects.create(user=self.teacher, offering=assigned)
        subject = Subject.objects.create(
            school=self.school, code="synthetic-art", name_en="Art", name_si="චිත්‍ර"
        )
        Offering.objects.create(school_class=primary_classes[0], subject=subject)

        self.client.force_login(self.teacher)
        response = self.client.get(reverse("dashboard"))
        self.assertContains(response, ">Primary class</span>", count=2)
        self.assertContains(response, ">You teach</span>", count=1)
        self.assertContains(response, "Art")
        groups = response.context["class_groups"]
        self.assertEqual(
            [(school_class.pk, school_class.is_primary) for school_class, _ in groups],
            [(school_class.pk, True) for school_class in primary_classes]
            + [(self.school_class.pk, False)],
        )

        self.client.force_login(self.principal)
        self.assertNotContains(self.client.get(reverse("dashboard")), ">Primary class</span>")

    def test_class_detail_shows_teacher_assignments_only_to_school_principals(self):
        ClassAssignment.objects.create(user=self.teacher, school_class=self.school_class)
        url = reverse("class-detail", args=[self.school_class.pk])
        response = self.client.get(url)
        self.assertContains(response, "Primary class teacher")
        self.assertEqual(response.context["primary_assignment"].user, self.teacher)
        self.assertEqual(
            [assignment.user for assignment in response.context["offerings"][0].active_teachers],
            [self.teacher],
        )
        self.client.force_login(self.teacher)
        self.assertNotContains(self.client.get(url), "Primary class teacher")

    def test_dashboard_navigation_and_profile_do_not_change_security_fields(self):
        response = self.client.get(reverse("dashboard"))
        self.assertContains(response, f'href="{reverse("dashboard")}" aria-current="page"')
        self.assertContains(response, reverse("class-detail", args=[self.school_class.pk]))
        self.assertContains(response, reverse("users"))
        self.assertNotContains(response, "data-theme-toggle")
        self.assertContains(response, reverse("preferences"))
        self.assertContains(response, "Welcome, demo-admin!")
        self.assertRedirects(
            self.client.post(
                reverse("profile"),
                {
                    "first_name": "Demo",
                    "last_name": "Principal",
                    "address": "41 Demo Lane",
                    "phone_number": "+94 000 000 000",
                    "staff_id_number": "DEMO-STAFF-01",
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
        self.assertFalse(self.principal.profile_setup_pending)
        self.assertEqual(self.principal.address, "41 Demo Lane")
        self.assertEqual(self.principal.phone_number, "+94 000 000 000")
        self.assertEqual(self.principal.staff_id_number, "DEMO-STAFF-01")
        self.assertContains(self.client.get(reverse("dashboard")), "Welcome, Demo!")
        self.assertNotIn("staff_id_number", self.client.get(reverse("api-me")).json())
        self.client.logout()
        self.assertRedirects(
            self.client.post(
                reverse("login"),
                {
                    "username": "demo-admin",
                    "password": "fixture-pass-319",
                },
            ),
            reverse("dashboard"),
        )
        self.assertIn("no-store", response["Cache-Control"])

    def test_any_staff_can_save_own_appearance_preferences(self):
        url = reverse("preferences")
        self.assertEqual(Client().get(url).status_code, 302)
        self.client.force_login(self.teacher)
        self.assertContains(self.client.get(url), "Save settings")
        bad = self.client.post(url, {"theme_preference": "invalid", "accent_preference": "blue"})
        self.assertEqual(bad.status_code, 422)
        self.assertContains(bad, 'data-theme="system" data-accent="default"', status_code=422)
        self.assertRedirects(
            self.client.post(
                url,
                {
                    "theme_preference": "dark",
                    "accent_preference": "blue",
                    "user_id": self.principal.pk,
                },
            ),
            url + "?saved=1",
        )
        self.teacher.refresh_from_db()
        self.principal.refresh_from_db()
        self.assertEqual(
            (self.teacher.theme_preference, self.teacher.accent_preference), ("dark", "blue")
        )
        self.assertEqual(
            (self.principal.theme_preference, self.principal.accent_preference),
            ("system", "default"),
        )
        another_browser = Client()
        another_browser.force_login(self.teacher)
        self.assertContains(
            another_browser.get(reverse("dashboard")), 'data-theme="dark" data-accent="blue"'
        )

    def test_self_password_change_keeps_the_session(self):
        self.principal.profile_setup_pending = False
        self.principal.save(update_fields=["profile_setup_pending"])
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

    def test_class_directory_filters_and_scopes_counts(self):
        medium = TeachingMedium.objects.create(
            code="demo", name_en="Demo medium", name_si="ආදර්ශ මාධ්‍යය"
        )
        other_class = SchoolClass.objects.create(
            year=self.school_class.year,
            grade=self.school_class.grade,
            medium=medium,
            section="B",
        )
        other_subject = Subject.objects.create(
            school=self.school,
            code="other",
            name_en="Other subject",
            name_si="වෙනත් විෂයය",
        )
        Offering.objects.create(school_class=self.school_class, subject=other_subject)
        url = reverse("classes")
        response = self.client.get(
            url,
            {
                "q": "6b",
                "year": other_class.year_id,
                "grade": 6,
                "medium": medium.pk,
            },
        )
        self.assertEqual(list(response.context["classes"]), [other_class])
        response = self.client.get(url, {"sort": "students", "direction": "desc"})
        rows = list(response.context["classes"])
        self.assertEqual(
            [(row.pk, row.student_count, row.subject_count) for row in rows],
            [
                (self.school_class.pk, 40, 2),
                (other_class.pk, 0, 0),
            ],
        )
        self.assertContains(response, 'aria-sort="descending"')
        self.client.force_login(self.teacher)
        rows = list(self.client.get(url).context["classes"])
        self.assertEqual(
            [(row.pk, row.student_count, row.subject_count) for row in rows],
            [
                (self.school_class.pk, None, 1),
            ],
        )

    def test_class_catalogue_options_are_rolling_and_materialised_only_on_save(self):
        current = timezone.localdate().year
        future = current + 5
        add = reverse("class-create", args=[self.school.pk])
        response = self.client.get(add)
        self.assertContains(response, f'value="year:{future}"')
        self.assertContains(response, 'value="grade:13"')
        self.assertFalse(
            AcademicYear.objects.filter(school=self.school, label=str(future)).exists()
        )
        values = {
            "year": f"year:{future}",
            "grade": "grade:13",
            "section": "aB",
            "medium": self.school_class.medium_id,
        }
        self.assertEqual(
            self.client.post(add, values | {"year": f"year:{future + 1}"}).status_code, 422
        )
        self.assertEqual(self.client.post(add, values).status_code, 302)
        row = SchoolClass.objects.get(year__label=str(future), grade__level=13)
        self.assertEqual(row.section, "AB")
        self.assertCountEqual(row.year.term_set.values_list("number", flat=True), [1, 2, 3])
        edit = reverse("class-edit", args=[self.school.pk, row.pk])
        self.assertContains(self.client.get(edit), 'value="grade:12"')
        self.assertEqual(
            self.client.post(edit, values | {"year": row.year_id, "grade": "grade:12"}).status_code,
            302,
        )
        row.refresh_from_db()
        self.assertEqual(row.grade.level, 12)

        protected = reverse("class-edit", args=[self.school.pk, self.school_class.pk])
        response = self.client.get(protected)
        self.assertTrue(response.context["form"].fields["year"].disabled)
        self.assertTrue(response.context["form"].fields["grade"].disabled)
        self.assertIn("13", dict(response.context["form"].fields["grade"].choices).values())
        self.assertEqual(self.client.post(protected, values | {"section": "a"}).status_code, 302)
        self.school_class.refresh_from_db()
        self.assertEqual(
            (
                self.school_class.year.label,
                self.school_class.grade.level,
                self.school_class.section,
            ),
            ("2027", 6, "A"),
        )
        duplicate = values | {
            "year": self.school_class.year_id,
            "grade": self.school_class.grade_id,
            "section": "a",
        }
        self.assertEqual(self.client.post(add, duplicate).status_code, 422)

    def test_subject_creation_class_creation_and_scope(self):
        add_subject = reverse("subject-create", args=[self.school.pk])
        payload = {"code": "practice", "name_en": "Practice", "name_si": "පුහුණුව"}
        self.assertEqual(self.client.post(add_subject, payload).status_code, 302)
        self.assertEqual(self.client.post(add_subject, payload).status_code, 422)
        subject = Subject.objects.get(code="practice")
        self.assertEqual(
            self.client.post(
                reverse("subject-edit", args=[self.school.pk, subject.pk]),
                payload | {"code": "practice-updated", "name_en": "Updated practice"},
            ).status_code,
            302,
        )
        subject.refresh_from_db()
        self.assertEqual(subject.code, "practice-updated")
        self.assertEqual(subject.name_en, "Updated practice")
        self.assertEqual(
            AuditEvent.objects.get(
                action="subject_saved",
                entity_id=subject.pk,
                details__code_before="practice",
            ).details["code_after"],
            "practice-updated",
        )
        self.assertEqual(
            self.client.post(
                reverse("subject-edit", args=[self.school.pk, subject.pk]),
                payload | {"code": "mathematics"},
            ).status_code,
            422,
        )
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

    def test_unified_student_form_filters_and_ordering(self):
        new_class = SchoolClass.objects.create(
            year=self.school_class.year,
            grade=self.school_class.grade,
            medium=self.school_class.medium,
            section="B",
        )
        add = reverse("student-add")
        values = {"school_class": new_class.pk, "display_id": "DEMO-041"}
        self.assertEqual(
            self.client.post(add, values | {"subjects": [self.offering.pk]}).status_code, 422
        )
        self.assertEqual(self.client.post(add, values).status_code, 302)
        students = reverse("students")
        response = self.client.get(
            students, {"q": "DEMO-", "school_class": new_class.pk, "status": "active"}
        )
        self.assertContains(response, "DEMO-041")
        self.assertNotContains(response, "DEMO-001")
        response = self.client.get(students, {"sort": "student", "direction": "desc"})
        self.assertContains(response, 'aria-sort="descending"')
        self.assertEqual(response.context["students"][0].student.display_id, "DEMO-041")

    def test_renaming_demo_subject_code_preserves_fixture_links_when_reseeded(self):
        subject = self.offering.subject
        url = reverse("subject-edit", args=[self.school.pk, subject.pk])
        payload = {"code": "MAT01", "name_en": subject.name_en, "name_si": subject.name_si}
        self.client.force_login(self.teacher)
        self.assertEqual(self.client.post(url, payload).status_code, 404)
        self.client.force_login(self.principal)
        self.assertEqual(self.client.post(url, payload).status_code, 302)
        assignments = self.offering.subjectassignment_set.count()
        assessment_ids = set(
            Assessment.objects.filter(offering=self.offering).values_list("pk", flat=True)
        )
        call_command("seed_demo", stdout=StringIO())
        subject.refresh_from_db()
        self.assertEqual(subject.code, "MAT01")
        self.assertFalse(Subject.objects.filter(school=self.school, code="mathematics").exists())
        self.assertEqual(self.offering.subject_id, subject.pk)
        self.assertEqual(self.offering.subjectassignment_set.count(), assignments)
        self.assertEqual(
            set(Assessment.objects.filter(offering=self.offering).values_list("pk", flat=True)),
            assessment_ids,
        )

    def test_subject_directory_groups_offerings_and_respects_scope_and_filters(self):
        other_class = SchoolClass.objects.create(
            year=self.school_class.year,
            grade=self.school_class.grade,
            medium=self.school_class.medium,
            section="B",
        )
        other_offering = Offering.objects.create(
            school_class=other_class, subject=self.offering.subject
        )
        unassigned = Subject.objects.create(
            school=self.school,
            code="art",
            name_en="Art",
            name_si="කලාව",
        )
        url = reverse("subjects")
        response = self.client.get(url, {"q": "mathematics"})
        rows = response.context["subject_rows"]
        self.assertEqual(len(rows), 1)
        self.assertEqual(
            {row.pk for row in rows[0].listed_offerings}, {other_offering.pk, self.offering.pk}
        )
        response = self.client.get(
            url, {"school_class": other_class.pk, "year": other_class.year_id}
        )
        self.assertEqual(response.context["subject_rows"][0].listed_offerings, [other_offering])
        response = self.client.get(url, {"availability": "unassigned", "q": "කලාව"})
        self.assertEqual(response.context["subject_rows"], [unassigned])
        response = self.client.get(url, {"sort": "code", "direction": "desc"})
        self.assertEqual(response.context["subject_rows"], [self.offering.subject, unassigned])
        self.assertContains(response, 'aria-sort="descending"')
        self.client.force_login(self.teacher)
        response = self.client.get(url)
        self.assertEqual(response.context["subject_rows"][0].listed_offerings, [self.offering])
        self.assertNotContains(response, "Add subject")
        self.assertNotContains(response, str(other_offering.pk))

    def test_transfer_carries_shared_subject_and_keeps_original_mark(self):
        destination = SchoolClass.objects.create(
            year=self.school_class.year,
            grade=self.school_class.grade,
            medium=self.school_class.medium,
            section="B",
        )
        common = Offering.objects.create(school_class=destination, subject=self.offering.subject)
        another = Subject.objects.create(
            school=self.school,
            code="destination-only",
            name_en="New subject",
            name_si="නව විෂයය",
        )
        Offering.objects.create(school_class=destination, subject=another)
        source = Enrolment.objects.get(student__display_id="DEMO-001")
        participant = Assessment.objects.get(mode="individual").participants.get(enrolment=source)
        mark = StudentMark.objects.create(participant=participant, status="scored", score=7)
        url = reverse("student-transfer", args=[self.school_class.pk, source.pk])
        ClassAssignment.objects.create(user=self.teacher, school_class=self.school_class)
        self.client.force_login(self.teacher)
        self.assertEqual(self.client.post(url, {"destination": destination.pk}).status_code, 404)
        self.client.force_login(self.principal)
        self.assertEqual(
            self.client.post(url, {"destination": self.school_class.pk}).status_code, 422
        )
        self.assertEqual(self.client.post(url, {"destination": destination.pk}).status_code, 302)
        source.refresh_from_db()
        successor = source.next_enrolment
        self.assertFalse(source.active)
        self.assertTrue(successor.active)
        self.assertEqual(successor.student_id, source.student_id)
        self.assertEqual(successor.subjectenrolment_set.get(active=True).offering_id, common.pk)
        self.assertFalse(source.subjectenrolment_set.get().active)
        mark.refresh_from_db()
        self.assertEqual(mark.participant.enrolment_id, source.pk)
        self.assertEqual(mark.score, 7)
        self.assertEqual(self.client.post(url, {"destination": destination.pk}).status_code, 404)
        response = self.client.get(reverse("students"), {"status": "transferred"})
        self.assertContains(response, "DEMO-001")
        self.assertNotContains(response, "DEMO-002")
        response = self.client.get(reverse("student-edit", args=[destination.pk, successor.pk]))
        self.assertContains(response, "Class enrolment history")
        original = self.client.get(reverse("student-edit", args=[self.school_class.pk, source.pk]))
        self.assertContains(original, "Activities in the original class")
        self.assertContains(original, reverse("assessment", args=[participant.assessment_id]))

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
        self.assertFalse(teacher.must_change_password)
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
        log = self.client.get(reverse("activity-log"))
        self.assertContains(log, "Primary class assignments: None assigned → 6A · 2027")
        self.assertContains(
            log, "Subject teaching assignments: None assigned → Mathematics · 6A · 2027"
        )
        self.assertContains(log, "Account sign-in: Enabled → Disabled")

    def test_legacy_staff_access_log_shows_saved_access_without_guessing_previous_state(self):
        AuditEvent.objects.create(
            actor=self.principal,
            school=self.school,
            action="staff_access_saved",
            entity_id=self.teacher.pk,
            details={"active": True, "classes": [str(self.school_class.pk)], "offerings": []},
        )
        log = self.client.get(reverse("activity-log"))
        self.assertContains(log, "Previous access was not recorded.")
        self.assertContains(log, "Primary class assignments: 6A · 2027")
        self.assertContains(log, "Account sign-in: Enabled")

    def test_admin_cannot_globally_disable_a_staff_member_of_another_school(self):
        SchoolRole.objects.create(
            user=self.teacher, school=self.other_school, role=SchoolRole.Role.MEMBER
        )
        edit = reverse("user-edit", args=[self.school.pk, self.teacher.pk])
        self.assertEqual(self.client.post(edit, {}).status_code, 302)
        self.teacher.refresh_from_db()
        self.assertTrue(self.teacher.is_active)

    def test_user_directory_filters_and_opens_scoped_staff_details(self):
        self.teacher.first_name = "Demo"
        self.teacher.last_name = "Teacher"
        self.teacher.staff_id_number = "DEMO-ID-01"
        self.teacher.address = "42 Sample Lane"
        self.teacher.save(update_fields=["first_name", "last_name", "staff_id_number", "address"])
        users = reverse("users")
        response = self.client.get(
            users, {"q": "Demo Teacher", "status": "active", "access": "managed"}
        )
        self.assertContains(response, "demo-teacher")
        self.assertNotContains(response, "DEMO-ID-01")
        self.assertEqual(len(response.context["staff_rows"]), 1)
        response = self.client.get(users, {"sort": "username", "direction": "desc"})
        self.assertEqual(response.context["staff_rows"][0][1], self.teacher)
        self.assertContains(response, 'aria-sort="descending"')
        detail = reverse("user-detail", args=[self.school.pk, self.teacher.pk])
        self.assertContains(self.client.get(detail), "42 Sample Lane")
        SchoolRole.objects.create(
            user=self.teacher, school=self.other_school, role=SchoolRole.Role.MEMBER
        )
        self.assertNotContains(self.client.get(detail), "42 Sample Lane")
        self.client.force_login(self.teacher)
        self.assertEqual(self.client.get(detail).status_code, 404)

    def test_delete_unused_and_archive_staff_with_history(self):
        unused = get_user_model().objects.create_user(username="demo-unused")
        SchoolRole.objects.create(user=unused, school=self.school, role=SchoolRole.Role.MEMBER)
        delete_unused = reverse("user-delete", args=[self.school.pk, unused.pk])
        self.assertContains(self.client.get(delete_unused), "will be permanently deleted")
        self.assertEqual(self.client.post(delete_unused, {}).status_code, 422)
        self.assertTrue(get_user_model().objects.filter(pk=unused.pk).exists())
        self.assertEqual(self.client.post(delete_unused, {"confirm": "on"}).status_code, 302)
        self.assertFalse(get_user_model().objects.filter(pk=unused.pk).exists())
        self.assertTrue(
            AuditEvent.objects.filter(entity_id=unused.pk, action="staff_deleted").exists()
        )

        delete_teacher = reverse("user-delete", args=[self.school.pk, self.teacher.pk])
        self.assertContains(self.client.get(delete_teacher), "will be archived")
        self.assertEqual(
            self.client.post(
                reverse("user-delete", args=[self.school.pk, self.principal.pk]),
                {"confirm": "on"},
            ).status_code,
            404,
        )
        other_membership = SchoolRole.objects.create(
            user=self.teacher,
            school=self.other_school,
            role=SchoolRole.Role.MEMBER,
        )
        self.assertEqual(self.client.post(delete_teacher, {"confirm": "on"}).status_code, 404)
        other_membership.delete()
        self.assertEqual(self.client.post(delete_teacher, {"confirm": "on"}).status_code, 302)
        self.teacher.refresh_from_db()
        self.assertIsNotNone(self.teacher.deleted_at)
        self.assertFalse(self.teacher.is_active)
        self.assertFalse(self.teacher.has_usable_password())
        self.assertFalse(SubjectAssignment.objects.get(user=self.teacher).active)
        self.assertTrue(Assessment.objects.filter(teacher=self.teacher).exists())
        self.assertNotContains(self.client.get(reverse("users")), "demo-teacher")
        self.assertEqual(
            self.client.get(
                reverse("user-edit", args=[self.school.pk, self.teacher.pk])
            ).status_code,
            404,
        )

    def test_required_first_sign_in_password_change_blocks_workspace_and_api(self):
        temporary = "fiction-test-001"
        replacement = "replacement-901-test"
        self.assertEqual(
            self.client.post(
                reverse("user-create", args=[self.school.pk]),
                {
                    "username": "demo-temporary",
                    "password1": temporary,
                    "password2": temporary,
                    "must_change_password": "on",
                },
            ).status_code,
            302,
        )
        teacher = get_user_model().objects.get(username="demo-temporary")
        self.assertTrue(teacher.must_change_password)
        browser = Client()
        password_page = reverse("password_change")
        login = browser.post(
            reverse("login"),
            {
                "username": teacher.username,
                "password": temporary,
            },
            follow=True,
        )
        self.assertEqual(login.redirect_chain[-1], (password_page, 302))
        self.assertRedirects(browser.get(reverse("classes")), password_page)
        api = browser.get(reverse("api-me"))
        self.assertEqual(api.status_code, 403)
        self.assertEqual(api.json(), {"error": "password_change_required"})
        self.assertContains(
            browser.post(
                password_page,
                {
                    "old_password": temporary,
                    "new_password1": temporary,
                    "new_password2": temporary,
                },
            ),
            "Choose a password different",
        )
        teacher.refresh_from_db()
        self.assertTrue(teacher.must_change_password)
        self.assertRedirects(
            browser.post(
                password_page,
                {
                    "old_password": temporary,
                    "new_password1": replacement,
                    "new_password2": replacement,
                },
            ),
            reverse("profile"),
        )
        teacher.refresh_from_db()
        self.assertFalse(teacher.must_change_password)
        self.assertTrue(teacher.check_password(replacement))
        self.assertEqual(browser.get(reverse("api-me")).status_code, 200)
        self.assertEqual(browser.get(reverse("dashboard")).status_code, 200)
