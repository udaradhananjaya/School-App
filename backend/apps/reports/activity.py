from dataclasses import dataclass
from decimal import Decimal

from openpyxl import Workbook

from apps.assessments.calculations import direct_percentage, display_percentage, mean_percentage
from apps.assessments.models import Assessment, MarkStatus
from apps.assessments.selectors import groups, participants
from apps.assessments.services import mark_value


@dataclass(frozen=True)
class ResultRow:
    label: str
    status: str
    score: Decimal | None
    percentage: Decimal | None


@dataclass(frozen=True)
class ActivityReport:
    rows: list[ResultRow]
    scored_count: int
    recorded_count: int
    mean: Decimal | None


def activity_report(assessment):
    is_group = assessment.mode == Assessment.Mode.GROUP
    rows = []
    scores = []
    recorded_count = 0
    for record in groups(assessment) if is_group else participants(assessment):
        label = record.name if is_group else record.enrolment.student.display_id
        value = mark_value(record)
        recorded_count += value.status != MarkStatus.MISSING
        percentage = None
        if value.status == MarkStatus.SCORED:
            scores.append(value.score)
            percentage = display_percentage(direct_percentage(value.score, assessment.maximum))
        rows.append(ResultRow(label, MarkStatus(value.status).label, value.score, percentage))
    mean = mean_percentage(scores, assessment.maximum)
    return ActivityReport(
        rows,
        len(scores),
        recorded_count,
        display_percentage(mean) if mean is not None else None,
    )


def append_row(sheet, values):
    sheet.append(values)
    # Write text cells as literal strings, including formula-like user input.
    for cell, value in zip(sheet[sheet.max_row], values, strict=True):
        if isinstance(value, str):
            cell.data_type = "s"


def write_workbook(output, assessment, report):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Synthetic activity"
    append_row(sheet, ["Synthetic and provisional — not an official report"])
    append_row(sheet, ["Activity", assessment.title])
    append_row(sheet, ["Criterion", assessment.criterion])
    append_row(sheet, ["Mode", str(assessment.get_mode_display())])
    append_row(sheet, ["Maximum score", assessment.maximum])
    append_row(sheet, ["Recorded rows", report.recorded_count])
    append_row(sheet, ["Scored rows", report.scored_count])
    append_row(sheet, ["Mean of scored rows (%)", report.mean])
    append_row(sheet, ["Record", "Status", "Score", "Percentage (%)"])
    for row in report.rows:
        append_row(sheet, [row.label, str(row.status), row.score, row.percentage])
    sheet.freeze_panes = "C10"
    for column in "ABCD":
        sheet.column_dimensions[column].width = 32
    workbook.save(output)
