from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.db.models import F
from django.utils import translation
from django.utils.translation import gettext_lazy as _

from apps.academics.models import AcademicYear, Grade, Offering, SchoolClass, Subject
from apps.accounts.models import User


def translated_name(record):
    return record.name_si if translation.get_language() == "si" else record.name_en


class NamedChoice(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return translated_name(obj)


class ClassChoices(forms.ModelMultipleChoiceField):
    def label_from_instance(self, obj):
        return f"{obj.label} · {obj.year.label}"


class OfferingChoices(forms.ModelMultipleChoiceField):
    def label_from_instance(self, obj):
        return f"{obj.school_class.label} · {obj.school_class.year.label} / {translated_name(obj.subject)}"


class SubjectChoices(forms.ModelMultipleChoiceField):
    def label_from_instance(self, obj):
        return translated_name(obj)


class ProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["first_name", "last_name"]
        labels = {"first_name": _("First name"), "last_name": _("Last name")}


class StaffCreateForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = User
        fields = ["username"]
        labels = {"username": _("Login ID")}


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
        self.fields["code"].disabled = not self.instance._state.adding

    def clean_code(self):
        code = self.cleaned_data["code"]
        if (
            self.instance._state.adding
            and Subject.objects.filter(school=self.instance.school, code=code).exists()
        ):
            raise forms.ValidationError(_("This subject code already exists at this school."))
        return code


class SchoolClassForm(forms.ModelForm):
    year = forms.ModelChoiceField(queryset=AcademicYear.objects.none(), label=_("Academic year"))
    grade = forms.ModelChoiceField(queryset=Grade.objects.none(), label=_("Grade"))
    subjects = SubjectChoices(
        queryset=Subject.objects.none(),
        required=False,
        label=_("Add subject offerings"),
        widget=forms.CheckboxSelectMultiple,
        help_text=_("Existing offerings are kept to preserve enrolments and marks."),
    )

    class Meta:
        model = SchoolClass
        fields = ["year", "grade", "section", "medium"]
        field_classes = {"medium": NamedChoice}
        labels = {"section": _("Section"), "medium": _("Teaching medium")}

    def __init__(self, school, **kwargs):
        super().__init__(**kwargs)
        editing = not self.instance._state.adding
        self.fields["year"].queryset = AcademicYear.objects.filter(school=school).order_by("-label")
        self.fields["year"].label_from_instance = lambda row: row.label
        self.fields["grade"].queryset = Grade.objects.filter(school=school).order_by("level")
        self.fields["grade"].label_from_instance = lambda row: str(row.level)
        self.fields["year"].disabled = self.fields["grade"].disabled = editing
        subjects = Subject.objects.filter(school=school)
        if editing:
            subjects = subjects.exclude(offering__school_class=self.instance)
        self.fields["subjects"].queryset = subjects.order_by("name_en")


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
