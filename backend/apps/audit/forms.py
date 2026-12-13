from django import forms
from django.utils.translation import gettext_lazy as _

from apps.academics.models import School


class AuditFilters(forms.Form):
    q = forms.CharField(required=False, max_length=150, label=_("Search by name, action or ID"))
    school = forms.ModelChoiceField(
        queryset=School.objects.none(),
        required=False,
        empty_label=_("All schools"),
        label=_("School"),
    )
    kind = forms.ChoiceField(
        required=False,
        label=_("Event type"),
        choices=[
            ("", _("All events")),
            ("change", _("Saved changes")),
            ("request", _("Application requests")),
            ("auth", _("Sign-ins and sign-outs")),
        ],
    )
    result = forms.ChoiceField(
        required=False,
        label=_("Outcome"),
        choices=[
            ("", _("All results")),
            ("2", _("Success")),
            ("3", _("Redirect")),
            ("error", _("Error")),
        ],
    )
    after = forms.DateField(
        required=False, label=_("From date"), widget=forms.DateInput(attrs={"type": "date"})
    )
    before = forms.DateField(
        required=False, label=_("To date"), widget=forms.DateInput(attrs={"type": "date"})
    )

    def __init__(self, schools, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["school"].queryset = schools
        self.fields["school"].label_from_instance = lambda school: school.name

    def clean(self):
        values = super().clean()
        if values.get("after") and values.get("before") and values["after"] > values["before"]:
            self.add_error("before", _("The end date cannot be earlier than the start date."))
        return values
