from decimal import Decimal
from uuid import UUID

from django import forms
from django.core.exceptions import ValidationError
from django.utils.translation import gettext as _

from apps.academics.models import Term

from .models import Assessment, MarkStatus
from .services import DraftChanges, MarkValue, mark_value, validate_mark


class AssessmentForm(forms.ModelForm):
    term = forms.TypedChoiceField(coerce=UUID)
    maximum = forms.DecimalField(min_value=Decimal("0.0001"), max_digits=12, decimal_places=4)

    class Meta:
        model = Assessment
        fields = ["term", "title", "criterion", "category", "mode", "maximum"]

    def __init__(self, offering, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.terms = {
            term.pk: term
            for term in Term.objects.filter(year=offering.school_class.year).order_by("number")
        }
        self.fields["term"].choices = [
            (term.pk, _("Term %(number)s") % {"number": term.number})
            for term in self.terms.values()
        ]
        for field, label in {
            "term": _("Term"),
            "title": _("Activity title"),
            "criterion": _("Example criterion"),
            "category": _("Category"),
            "mode": _("Mode"),
            "maximum": _("Maximum score"),
        }.items():
            self.fields[field].label = label

    def clean_term(self):
        return self.terms[self.cleaned_data["term"]]


class DraftForm(forms.Form):
    revision = forms.IntegerField(min_value=0, widget=forms.HiddenInput)

    def __init__(self, assessment, roster, group_rows, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.assessment = assessment
        self.mark_rows = []
        self.member_rows = []
        self.initial["revision"] = assessment.revision
        is_group = assessment.mode == Assessment.Mode.GROUP
        if is_group:
            self.fields["group_name"] = forms.CharField(
                label=_("Add a group"),
                max_length=60,
                required=False,
            )
            for row in roster:
                name = f"member_{row.pk}"
                group_options = [("", _("Unassigned"))] + [
                    (group.pk, group.name)
                    for group in group_rows
                    if not group.sealed or group.pk == row.group_id
                ]
                self.fields[name] = forms.TypedChoiceField(
                    choices=group_options,
                    coerce=UUID,
                    empty_value=None,
                    required=False,
                    disabled=row.group is not None and row.group.sealed,
                    initial=row.group_id or "",
                    label=row.enrolment.student.display_id,
                )
                self.member_rows.append((row, self[name]))
        for row in group_rows if is_group else roster:
            label = row.name if is_group else row.enrolment.student.display_id
            current = mark_value(row)
            status = f"status_{row.pk}"
            score = f"score_{row.pk}"
            self.fields[status] = forms.ChoiceField(
                label=_("%(row)s status") % {"row": label},
                choices=MarkStatus.choices,
                initial=current.status,
            )
            self.fields[score] = forms.DecimalField(
                label=_("%(row)s score") % {"row": label},
                initial=format(current.score.normalize(), "f")
                if current.score is not None
                else None,
                required=False,
                min_value=0,
                max_value=assessment.maximum,
                max_digits=12,
                decimal_places=4,
                widget=forms.NumberInput(
                    attrs={
                        "data-score": "",
                        "step": "0.0001",
                        "inputmode": "decimal",
                        "enterkeyhint": "next",
                    }
                ),
            )
            self.mark_rows.append((row, label, self[score], self[status]))

    def clean(self):
        cleaned = super().clean()
        row_prefixes = ("status_", "score_", "member_")
        for name in self.data:
            if name.startswith(row_prefixes) and (
                name not in self.fields or len(self.data.getlist(name)) != 1
            ):
                raise ValidationError(_("The posted rows do not match this activity."))
        for _row, _label, score, status in self.mark_rows:
            if score.name in cleaned and status.name in cleaned:
                value = MarkValue(cleaned[status.name], cleaned[score.name])
                try:
                    validate_mark(value, self.assessment.maximum)
                except ValidationError as error:
                    self.add_error(score.name, error)
        return cleaned

    def changes(self):
        return DraftChanges(
            revision=self.cleaned_data["revision"],
            marks={
                row.pk: MarkValue(self.cleaned_data[status.name], self.cleaned_data[score.name])
                for row, _, score, status in self.mark_rows
            },
            memberships={
                row.pk: self.cleaned_data[field.name]
                for row, field in self.member_rows
                if field.name in self.data
            },
            group_name=self.cleaned_data.get("group_name", ""),
        )
