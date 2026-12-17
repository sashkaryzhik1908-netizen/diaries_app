from copy import deepcopy
from io import BytesIO
from pathlib import Path

from docx import Document
from docx.table import _Row

from morning_report.services.presentation_service import (
    build_patient_table,
    get_patient_age,
)

TEMPLATE_PATH = (
    Path(__file__).resolve().parents[1] / "documents" / "morning_report.docx"
)


def set_paragraph_text(paragraph, text):
    """Заменяет текст с сохранением форматирования."""

    if paragraph.runs:
        paragraph.runs[0].text = str(text)

        for run in paragraph.runs[1:]:
            run.text = ""
    else:
        paragraph.add_run(str(text))


def set_cell_text(cell, text):
    """Заполняет ячейку таблицы."""

    set_paragraph_text(cell.paragraphs[0], text)

    for paragraph in cell.paragraphs[1:]:
        paragraph._element.getparent().remove(paragraph._element)


def build_movement_text(report):
    """Формирует строку движения пациентов."""

    return (
        f"{report.report_date:%d.%m.%Y}  "
        f"Состояло – {report.initial_count}  "
        f"поступило – {report.admitted}  "
        f"переведено – {report.transferred}  "
        f"умер – {report.deceased}  "
        f"состоит – {report.current_count}"
    )


def format_age(age):
    """Возвращает возраст с правильным склонением."""

    if 11 <= age % 100 <= 14:
        return f"{age} лет"

    if age % 10 == 1:
        return f"{age} год"

    if 2 <= age % 10 <= 4:
        return f"{age} года"

    return f"{age} лет"


def build_patient_text(patient, report_date, number):
    age = get_patient_age(patient, report_date)

    return (
        f"{number}. {patient.full_name}\n"
        f"{patient.birth_date:%d.%m.%Y}  {format_age(age)}"
    )


def append_row(table, template_row):
    """Копирует строку с сохранением оформления."""

    row_element = deepcopy(template_row)

    table._tbl.append(row_element)

    return _Row(row_element, table)


def export_morning_report(report):
    """Формирует утреннюю сводку в формате Word."""

    document = Document(TEMPLATE_PATH)

    set_paragraph_text(
        document.paragraphs[0],
        build_movement_text(report),
    )

    table = document.tables[0]

    template_rows = [deepcopy(row._tr) for row in table.rows]

    for row in list(table.rows):
        table._tbl.remove(row._tr)

    for number, patient in enumerate(
        report.patients,
        start=1,
    ):
        patient_row = append_row(
            table,
            template_rows[0],
        )

        set_cell_text(
            patient_row.cells[0],
            build_patient_text(
                patient,
                report.report_date,
                number,
            ),
        )

        set_cell_text(
            patient_row.cells[3],
            f"Диагноз: {patient.diagnosis}",
        )

        append_row(table, template_rows[1])

        patient_data = build_patient_table(
            patient,
            report.report_date,
        )

        for index, values in enumerate(patient_data):
            template_index = min(
                index + 2,
                len(template_rows) - 1,
            )

            row = append_row(
                table,
                template_rows[template_index],
            )

            for cell, value in zip(row.cells, values):
                set_cell_text(cell, value)

    if not report.patients:
        table._element.getparent().remove(table._element)
    if report.deceased_patients:
        heading = document.add_paragraph()
        heading.add_run("Умершие пациенты:").bold = True

        document.add_paragraph(report.deceased_patients)

    output = BytesIO()

    document.save(output)

    output.seek(0)

    return output
