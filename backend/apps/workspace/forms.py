from django import forms
from django.contrib.auth.forms import PasswordChangeForm, UserCreationForm
from django.db.models import F
from django.utils import timezone, translation
from django.utils.translation import gettext_lazy as _

from apps.academics.models import (
    AcademicYear,
    Grade,
    Offering,
    School,
    SchoolClass,
    Subject,
    TeachingMedium,
)
from apps.accounts.models import User


def translated_name(record):
    return record.name_si if translation.get_language() == "si" else record.name_en


class NamedChoice(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return translated_name(obj)


class ClassChoices(forms.ModelMultipleChoiceField):
    def label_from_instance(self, obj):
        return f"{obj.label} · {obj.year.label}"


class ClassChoice(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return f"{obj.label} · {obj.year.label} · {obj.year.school.name}"


class OfferingChoices(forms.ModelMultipleChoiceField):
    def label_from_instance(self, obj):
        return f"{obj.school_class.label} · {obj.school_class.year.label} / {translated_name(obj.subject)}"


class SubjectChoices(forms.ModelMultipleChoiceField):
    def label_from_instance(self, obj):
        return translated_name(obj)


class ProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["first_name", "last_name", "address", "phone_number", "staff_id_number"]
        labels = {
            "first_name": _("First name"),
            "last_name": _("Last name"),
            "address": _("Address"),
            "phone_number": _("Phone number"),
            "staff_id_number": _("Staff ID number"),
        }
        widgets = {
            "address": forms.Textarea(attrs={"rows": 3, "autocomplete": "street-address"}),
            "phone_number": forms.TextInput(attrs={"type": "tel", "autocomplete": "tel"}),
            "first_name": forms.TextInput(attrs={"autocomplete": "given-name"}),
            "last_name": forms.TextInput(attrs={"autocomplete": "family-name"}),
        }

    def save(self, commit=True):
        user = super().save(commit=False)
        user.profile_setup_pending = False
        if commit:
            user.save(update_fields=[*self.fields, "profile_setup_pending"])
        return user


class PreferencesForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["theme_preference", "accent_preference"]
        labels = {"theme_preference": _("Theme"), "accent_preference": _("Accent color")}

    def save(self, commit=True):
        user = super().save(commit=False)
        if commit:
            user.save(update_fields=list(self.fields))
        return user


class StaffCreateForm(UserCreationForm):
    field_order = ["username", "password1", "password2", "must_change_password"]
    must_change_password = forms.BooleanField(
        required=False,
        label=_("Require a password change at first sign-in"),
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ["username", "must_change_password"]
        labels = {"username": _("Login ID")}


class StaffPasswordChangeForm(PasswordChangeForm):
    def clean(self):
        cleaned = super().clean()
        password = cleaned.get("new_password2")
        if self.user.must_change_password and password and password == cleaned.get("old_password"):
            self.add_error(
                "new_password2", _("Choose a password different from your temporary password.")
            )
        return cleaned

    def save(self, commit=True):
        user = super().save(commit=False)
        user.must_change_password = False
        if commit:
            user.save(update_fields=["password", "must_change_password"])
        return user


class StaffAssignmentsForm(forms.Form):
    classes = ClassChoices(
        queryset=SchoolClass.objects.none(),
        required=False,
        label=_("Primary class assignments"),
        widget=forms.CheckboxSelectMultiple,
    )
    offerings = OfferingChoices(
        queryset=Offering.objects.none(),
        required=False,
        label=_("Subject teaching assignments"),
        widget=forms.CheckboxSelectMultiple,
    )

    def __init__(self, school, user, *, can_set_active, data=None):
        super().__init__(data)
        self.fields["classes"].queryset = (
            SchoolClass.objects.filter(
                year__school=school,
                grade__school=school,
            )
            .select_related("year", "grade")
            .order_by("-year__label", "grade__level", "section")
        )
        self.fields["offerings"].queryset = (
            Offering.objects.filter(
                school_class__year__school=school,
                school_class__grade__school=school,
                subject__school=school,
            )
            .select_related("school_class__year", "school_class__grade", "subject")
            .order_by("school_class__section", "subject__name_en")
        )
        self.initial["classes"] = user.classassignment_set.filter(
            school_class__year__school=school,
            active=True,
        ).values_list("school_class_id", flat=True)
        self.initial["offerings"] = user.subjectassignment_set.filter(
            offering__school_class__year__school=school,
            active=True,
        ).values_list("offering_id", flat=True)
        if can_set_active:
            self.fields["active"] = forms.BooleanField(
                required=False, label=_("Account can sign in"), initial=user.is_active
            )


class StaffFilters(forms.Form):
    q = forms.CharField(required=False, max_length=150, label=_("Search by name or login ID"))
    school = forms.ModelChoiceField(
        queryset=School.objects.none(),
        required=False,
        label=_("School"),
        empty_label=_("All schools"),
    )
    status = forms.ChoiceField(
        required=False,
        label=_("Status"),
        choices=[
            ("", _("All statuses")),
            ("active", _("Active")),
            ("inactive", _("Inactive")),
        ],
    )
    access = forms.ChoiceField(
        required=False,
        label=_("Access"),
        choices=[
            ("", _("All accounts")),
            ("managed", _("Manageable account")),
            ("protected", _("Protected account")),
        ],
    )

    def __init__(self, schools, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["school"].queryset = schools
        self.fields["school"].label_from_instance = lambda school: school.name


class StaffDeleteForm(forms.Form):
    confirm = forms.BooleanField(label=_("I confirm removing this staff account."))


class SubjectForm(forms.ModelForm):
    class Meta:
        model = Subject
        fields = ["code", "name_en", "name_si"]
        labels = {
            "code": _("Subject code"),
            "name_en": _("English name"),
            "name_si": _("Sinhala name"),
        }

    def __init__(self, school, **kwargs):
        super().__init__(**kwargs)
        self.instance.school = school

    def clean_code(self):
        code = self.cleaned_data["code"]
        if (
            Subject.objects.filter(school=self.instance.school, code=code)
            .exclude(pk=self.instance.pk)
            .exists()
        ):
            raise forms.ValidationError(_("This subject code already exists at this school."))
        return code


class SchoolClassForm(forms.Form):
    year = forms.ChoiceField(label=_("Academic year"))
    grade = forms.ChoiceField(label=_("Grade"))
    section = forms.CharField(max_length=12, label=_("Section"))
    medium = NamedChoice(queryset=TeachingMedium.objects.all(), label=_("Teaching medium"))
    subjects = SubjectChoices(
        queryset=Subject.objects.none(),
        required=False,
        label=_("Add subject offerings"),
        widget=forms.CheckboxSelectMultiple,
        help_text=_("Existing offerings are kept to preserve enrolments and marks."),
    )

    def __init__(self, school, *, instance=None, **kwargs):
        super().__init__(**kwargs)
        self.instance = instance
        current_year = timezone.localdate().year
        years = {row.label: row for row in AcademicYear.objects.filter(school=school)}
        grades = {row.level: row for row in Grade.objects.filter(school=school)}
        for year in range(current_year, current_year + 6):
            years.setdefault(str(year), year)
        for level in range(6, 14):
            grades.setdefault(level, level)
        self.years = {
            str(row.pk) if isinstance(row, AcademicYear) else f"year:{row}": row
            for _, row in sorted(years.items(), reverse=True)
        }
        self.grades = {
            str(row.pk) if isinstance(row, Grade) else f"grade:{row}": row
            for _, row in sorted(grades.items())
        }
        self.fields["year"].choices = [("", "---------")] + [
            (key, row.label if isinstance(row, AcademicYear) else str(row))
            for key, row in self.years.items()
        ]
        self.fields["grade"].choices = [("", "---------")] + [
            (key, str(row.level if isinstance(row, Grade) else row))
            for key, row in self.grades.items()
        ]
        subjects = Subject.objects.filter(school=school)
        if instance:
            self.initial.update(
                year=str(instance.year_id),
                grade=str(instance.grade_id),
                section=instance.section,
                medium=instance.medium_id,
            )
            if instance.has_linked_records():
                for key in ("year", "grade"):
                    self.fields[key].disabled = True
                    self.fields[key].help_text = _("Locked because this class has linked records.")
            subjects = subjects.exclude(offering__school_class=instance)
        self.fields["subjects"].queryset = subjects.order_by("name_en")

    def clean_year(self):
        return self.years[self.cleaned_data["year"]]

    def clean_grade(self):
        return self.grades[self.cleaned_data["grade"]]

    def clean_section(self):
        section = self.cleaned_data["section"].upper()
        if len(section) > self.fields["section"].max_length:
            raise forms.ValidationError(_("Use at most 12 characters after capitalisation."))
        return section

    def clean(self):
        values = super().clean()
        year, grade, section = (values.get(key) for key in ("year", "grade", "section"))
        if isinstance(year, AcademicYear) and isinstance(grade, Grade) and section:
            duplicate = SchoolClass.objects.filter(year=year, grade=grade, section=section)
            if self.instance:
                duplicate = duplicate.exclude(pk=self.instance.pk)
            if duplicate.exists():
                self.add_error(
                    "section", _("This section already exists in the selected year and grade.")
                )
        return values


class EnrolmentForm(forms.Form):
    display_id = forms.RegexField(
        r"^DEMO-[A-Z0-9][A-Z0-9-]*$",
        max_length=32,
        label=_("Synthetic student ID"),
        help_text=_("Use an ID such as DEMO-041. Do not enter a real name or school index number."),
    )
    subjects = OfferingChoices(
        queryset=Offering.objects.none(),
        required=False,
        label=_("Subject enrolments"),
        widget=forms.CheckboxSelectMultiple,
    )

    def __init__(self, school_class, enrolment=None, **kwargs):
        super().__init__(**kwargs)
        self.fields["subjects"].queryset = (
            Offering.objects.filter(
                school_class=school_class,
                subject__school=F("school_class__year__school"),
            )
            .select_related("school_class__grade", "school_class__year", "subject")
            .order_by("subject__name_en")
        )
        if enrolment:
            self.fields["display_id"].disabled = True
            self.initial["display_id"] = enrolment.student.display_id
            self.initial["subjects"] = enrolment.subjectenrolment_set.filter(
                active=True
            ).values_list("offering_id", flat=True)
            self.fields["subjects"].disabled = not enrolment.active
            self.fields["withdraw"] = forms.BooleanField(
                required=False,
                label=_("Withdraw from this class"),
                disabled=not enrolment.active,
                initial=not enrolment.active,
                help_text=_(
                    "Keeps the enrolment and historical marks. This screen cannot restore it."
                ),
            )
        else:
            self.school_class = school_class

    def clean_display_id(self):
        display_id = self.cleaned_data["display_id"]
        if (
            not self.fields["display_id"].disabled
            and self.school_class.year.school.student_set.filter(display_id=display_id).exists()
        ):
            raise forms.ValidationError(_("This student ID is already registered at this school."))
        return display_id


class ClassOfferingCheckboxes(forms.CheckboxSelectMultiple):
    def create_option(self, name, value, label, selected, index, subindex=None, attrs=None):
        option = super().create_option(name, value, label, selected, index, subindex, attrs)
        option["attrs"]["data-class-id"] = str(value.instance.school_class_id)
        return option


class StudentCreateForm(EnrolmentForm):
    school_class = ClassChoice(queryset=SchoolClass.objects.none(), label=_("Class"))
    field_order = ["school_class", "display_id", "subjects"]

    def __init__(self, classes, **kwargs):
        super().__init__(None, **kwargs)
        self.fields["school_class"].queryset = classes
        subjects = self.fields["subjects"]
        subjects.widget = ClassOfferingCheckboxes()
        subjects.queryset = (
            Offering.objects.filter(
                school_class__in=classes.order_by(),
                subject__school=F("school_class__year__school"),
            )
            .select_related("school_class__grade", "school_class__year", "subject")
            .order_by("subject__name_en")
        )

    def clean_display_id(self):
        # The selected class is validated alongside the identifier in clean().
        return self.cleaned_data["display_id"]

    def clean(self):
        cleaned = super().clean()
        school_class = cleaned.get("school_class")
        if school_class is None:
            return cleaned
        display_id = cleaned.get("display_id")
        if (
            display_id
            and school_class.year.school.student_set.filter(display_id=display_id).exists()
        ):
            self.add_error("display_id", _("This student ID is already registered at this school."))
        if any(row.school_class_id != school_class.pk for row in cleaned.get("subjects", ())):
            self.add_error("subjects", _("Select only subjects offered by the chosen class."))
        return cleaned


class AcademicYearFilters(forms.Form):
    year = forms.ChoiceField(required=False, label=_("Academic year"))

    def __init__(self, classes, *args, **kwargs):
        super().__init__(*args, **kwargs)
        years = (
            AcademicYear.objects.filter(schoolclass__in=classes.order_by())
            .distinct()
            .order_by("-label", "school__name")
            .select_related("school")
        )
        self.fields["year"].choices = [("", _("All years"))] + [
            (year.pk, f"{year.label} · {year.school.name}") for year in years
        ]


class ClassYearFilters(AcademicYearFilters):
    school_class = ClassChoice(
        queryset=SchoolClass.objects.none(),
        required=False,
        label=_("Class"),
        empty_label=_("All classes"),
    )

    def __init__(self, classes, *args, **kwargs):
        super().__init__(classes, *args, **kwargs)
        self.fields["school_class"].queryset = classes


class ClassDirectoryFilters(AcademicYearFilters):
    field_order = ["q", "year", "grade", "medium"]
    q = forms.CharField(required=False, max_length=120, label=_("Search classes"))
    grade = forms.TypedChoiceField(required=False, coerce=int, label=_("Grade"))
    medium = NamedChoice(
        queryset=TeachingMedium.objects.none(),
        required=False,
        label=_("Teaching medium"),
        empty_label=_("All teaching mediums"),
    )

    def __init__(self, classes, *args, **kwargs):
        super().__init__(classes, *args, **kwargs)
        grades = classes.order_by("grade__level").values_list("grade__level", flat=True).distinct()
        self.fields["grade"].choices = [("", _("All grades"))] + [
            (grade, str(grade)) for grade in grades
        ]
        self.fields["medium"].queryset = TeachingMedium.objects.filter(
            pk__in=classes.order_by().values("medium_id"),
        ).order_by("name_en")


class StudentFilters(ClassYearFilters):
    field_order = ["q", "school_class", "year", "status"]
    q = forms.CharField(required=False, max_length=32, label=_("Search by synthetic ID"))
    status = forms.ChoiceField(
        required=False,
        label=_("Status"),
        choices=[
            ("", _("All statuses")),
            ("active", _("Active")),
            ("transferred", _("Transferred")),
            ("withdrawn", _("Withdrawn")),
        ],
    )


class SubjectFilters(ClassYearFilters):
    field_order = ["q", "school_class", "year", "availability"]
    q = forms.CharField(required=False, max_length=80, label=_("Search by name or code"))
    availability = forms.ChoiceField(
        required=False,
        label=_("Availability"),
        choices=[
            ("", _("All subjects")),
            ("offered", _("Offered")),
            ("unassigned", _("Not offered")),
        ],
    )


class StudentTransferForm(forms.Form):
    destination = ClassChoice(queryset=SchoolClass.objects.none(), label=_("Destination class"))

    def __init__(self, destinations, **kwargs):
        super().__init__(**kwargs)
        self.fields["destination"].queryset = destinations
