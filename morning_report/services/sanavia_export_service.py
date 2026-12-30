
from copy import deepcopy
from io import BytesIO
from pathlib import Path

from docx import Document
from docx.table import _Row
from docx.oxml.ns import qn

TEMPLATE_PATH = (
    Path(__file__).resolve().parents[1]
    / "documents"
    / "sanavia_report.docx"
)


def set_paragraph_text(paragraph, text):
    """Заменяет текст абзаца с сохранением форматирования."""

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
        paragraph._element.getparent().remove(
            paragraph._element
        )


def append_row(table, template_row):
    """Добавляет строку с сохранением оформления."""

    row_element = deepcopy(template_row)
    table._tbl.append(row_element)

    return _Row(row_element, table)


def format_date(value):
    """Форматирует дату."""

    return value.strftime("%d.%m.%Y") if value else "—"


def format_time(value):
    """Форматирует время."""

    return value.strftime("%H:%M") if value else "—"


def build_patient_data(patient, number):
    """Формирует значения девяти граф для пациента."""

    if (
        patient.hospital_admission_date
        and patient.icu_admission_date
    ):
        disease_day = (
            patient.icu_admission_date
            - patient.hospital_admission_date
        ).days + 1
    else:
        disease_day = "—"

    treatments = "\n".join(
        treatment.name
        for treatment in patient.treatments
    ) or "—"

    outcome = (
        patient.outcome.name
        if patient.outcome
        else "—"
    )

    return [
        number,
        "ОКБ хирургия",
        (
            f"{patient.full_name}\n"
            f"{format_date(patient.birth_date)}"
        ),
        (
            f"{format_date(patient.icu_admission_date)}\n"
            f"{format_time(patient.icu_admission_time)}"
        ),
        disease_day,
        patient.diagnosis or "—",
        treatments,
        outcome,
        patient.result or "—",
    ]


def export_sanavia_report(report):
    """Формирует отчёт «Санавиа» в формате Word."""

    document = Document(TEMPLATE_PATH)

    # Подставляем дату отчёта в заголовок.
    set_paragraph_text(
        document.paragraphs[0],
        f"Мониторинг за {report.report_date:%d.%m.%Y} г.",
    )

    table = document.tables[0]
    # Отключаем повторение шапки таблицы на следующих страницах.
    header_row = table.rows[0]
    tr_pr = header_row._tr.get_or_add_trPr()

    for element in tr_pr.findall(qn("w:tblHeader")):
        tr_pr.remove(element)
    # Вторая строка шаблона используется как образец оформления.
    template_row = deepcopy(table.rows[1]._tr)

    # Удаляем все строки с данными, сохраняя заголовок.
    for row in list(table.rows)[1:]:
        table._tbl.remove(row._tr)

    # Добавляем по одной строке на каждого пациента.
    for number, patient in enumerate(
        report.patients,
        start=1,
    ):
        row = append_row(table, template_row)

        values = build_patient_data(patient, number)

        for cell, value in zip(row.cells, values):
            set_cell_text(cell, value)

    output = BytesIO()
    document.save(output)
    output.seek(0)

    return output
