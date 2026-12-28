from datetime import date
from io import BytesIO

import pytest
from docx import Document
from sqlalchemy import select

from app.extensions import db
from morning_report.models import FluidBalanceIndicator
from morning_report.services.export_service import (
    TEMPLATE_PATH,
    build_movement_text,
    build_patient_text,
    export_morning_report,
    format_age,
    set_cell_text,
    set_paragraph_text,
)
from morning_report.services.fluid_balance_service import (
    add_fluid_indicator,
)
from morning_report.services.laboratory_service import (
    save_lab_results,
)
from morning_report.services.patient_service import (
    create_patient,
    deactivate_patient,
)
from morning_report.services.report_service import (
    add_patient_to_report,
    create_report,
)


def get_document_text(document):
    """Возвращает текст параграфов и таблиц документа."""
    parts = [paragraph.text for paragraph in document.paragraphs]

    for table in document.tables:
        for row in table.rows:
            parts.extend(cell.text for cell in row.cells)

    return "\n".join(parts)


def test_word_template_exists():
    assert TEMPLATE_PATH.is_file()


def test_word_template_structure():
    document = Document(TEMPLATE_PATH)

    assert len(document.paragraphs) >= 1
    assert len(document.tables) >= 1

    table = document.tables[0]

    assert len(table.rows) >= 12
    assert len(table.columns) == 8


@pytest.mark.parametrize(
    ("age", "expected"),
    [
        (0, "0 лет"),
        (1, "1 год"),
        (2, "2 года"),
        (3, "3 года"),
        (4, "4 года"),
        (5, "5 лет"),
        (11, "11 лет"),
        (12, "12 лет"),
        (13, "13 лет"),
        (14, "14 лет"),
        (21, "21 год"),
        (22, "22 года"),
        (25, "25 лет"),
        (46, "46 лет"),
        (101, "101 год"),
        (111, "111 лет"),
        (112, "112 лет"),
    ],
)
def test_format_age(age, expected):
    assert format_age(age) == expected


def test_build_movement_text(morning_report):
    assert build_movement_text(morning_report) == (
        "30.11.2026  Состояло – 1  поступило – 0  переведено – 0  умер – 0  состоит – 1"
    )


def test_build_patient_text(report_patient):
    result = build_patient_text(
        report_patient,
        date(2026, 11, 30),
        1,
    )

    assert result == ("1. Тестовый Пациент\n15.05.1980  46 лет")


def test_set_paragraph_text_preserves_formatting():
    document = Document()
    paragraph = document.add_paragraph()

    run = paragraph.add_run("Старый текст")
    run.bold = True

    paragraph.add_run("Дополнительный текст")

    set_paragraph_text(paragraph, "Новый текст")

    assert paragraph.text == "Новый текст"
    assert paragraph.runs[0].bold is True
    assert paragraph.runs[1].text == ""


def test_set_paragraph_text_without_runs():
    document = Document()
    paragraph = document.add_paragraph()

    set_paragraph_text(paragraph, "Новый текст")

    assert paragraph.text == "Новый текст"


def test_set_cell_text_removes_extra_paragraphs():
    document = Document()
    table = document.add_table(rows=1, cols=1)

    cell = table.cell(0, 0)
    cell.text = "Старый текст"
    cell.add_paragraph("Дополнительный текст")

    set_cell_text(cell, "Новый текст")

    assert cell.text == "Новый текст"
    assert len(cell.paragraphs) == 1


def test_export_returns_bytes_io(morning_report):
    output = export_morning_report(morning_report)

    assert isinstance(output, BytesIO)
    assert output.tell() == 0
    assert len(output.getvalue()) > 0


def test_export_creates_valid_docx(morning_report):
    output = export_morning_report(morning_report)

    document = Document(output)

    assert len(document.paragraphs) >= 1
    assert len(document.tables) == 1


def test_export_contains_movement(morning_report):
    document = Document(export_morning_report(morning_report))

    assert document.paragraphs[0].text == (build_movement_text(morning_report))


def test_export_contains_patient_data(morning_report):
    document = Document(export_morning_report(morning_report))

    text = get_document_text(document)

    assert "1. Тестовый Пациент" in text
    assert "15.05.1980" in text
    assert "46 лет" in text
    assert "Диагноз: Тестовый диагноз" in text


def test_export_single_patient_table(morning_report):
    document = Document(export_morning_report(morning_report))

    table = document.tables[0]

    assert len(table.rows) == 12
    assert len(table.columns) == 8


def test_export_contains_laboratory_results(
    morning_report,
    report_patient,
    laboratory_indicators,
):
    save_lab_results(
        report_patient,
        (
            "Дата завершения заказа: 29.11.2026 08:00\n"
            "Креатинин - 150 мкмоль/л;\n"
            "Дата завершения заказа: 30.11.2026 08:00\n"
            "Гемоглобин - 120 г/л;"
        ),
    )

    document = Document(export_morning_report(morning_report))

    table = document.tables[0]

    assert table.rows[2].cells[0].text == "Гемоглобин"
    assert table.rows[2].cells[1].text == "120"

    assert table.rows[9].cells[4].text == "Креатинин"
    assert table.rows[9].cells[5].text == "150 (29.11)"


def test_export_contains_fluid_balances(
    morning_report,
    report_patient,
):
    values = {
        "ВВЕДЕНО": 2500,
        "ДИУРЕЗ": 1800,
        "ВЫДЕЛЕНО": 2100,
    }

    for item in report_patient.fluid_balances:
        item.value = values[item.name]

    document = Document(export_morning_report(morning_report))

    table = document.tables[0]

    assert table.rows[9].cells[6].text == "ВВЕДЕНО"
    assert table.rows[9].cells[7].text == "2500"

    assert table.rows[10].cells[6].text == "ВЫДЕЛЕНО"
    assert table.rows[10].cells[7].text == "2100"

    assert table.rows[11].cells[6].text == "ДИУРЕЗ"
    assert table.rows[11].cells[7].text == "1800"


def test_export_preserves_zero_fluid_value(
    morning_report,
    report_patient,
):
    item = next(
        item
        for item in report_patient.fluid_balances
        if item.name == "ДИУРЕЗ"
    )

    item.value = 0

    document = Document(export_morning_report(morning_report))

    table = document.tables[0]

    assert table.rows[11].cells[6].text == "ДИУРЕЗ"
    assert table.rows[11].cells[7].text == "0"


def test_export_contains_additional_fluid_indicator(
    morning_report,
    report_patient,
):
    indicator = db.session.scalar(
        select(FluidBalanceIndicator).where(FluidBalanceIndicator.name == "Дренажи")
    )

    item = add_fluid_indicator(
        report_patient,
        indicator.id,
    )

    item.value = 350

    document = Document(export_morning_report(morning_report))

    table = document.tables[0]

    assert len(table.rows) == 13
    assert table.rows[12].cells[6].text == "Дренажи"
    assert table.rows[12].cells[7].text == "350"


def test_export_multiple_patients(morning_report):
    second_patient = create_patient(
        full_name="Второй пациент",
        birth_date=date(1990, 1, 1),
        diagnosis="Второй диагноз",
        admission_date=date(2026, 11, 30),
    )

    add_patient_to_report(
        morning_report,
        second_patient,
    )

    db.session.commit()

    document = Document(export_morning_report(morning_report))

    table = document.tables[0]

    assert len(table.rows) == 24

    assert "1. Тестовый Пациент" in table.rows[0].cells[0].text
    assert "2. Второй пациент" in table.rows[12].cells[0].text

    assert table.rows[12].cells[3].text == ("Диагноз: Второй диагноз")


def test_export_multiple_patients_with_extended_table(
    morning_report,
    report_patient,
):
    indicator = db.session.scalar(
        select(FluidBalanceIndicator).where(FluidBalanceIndicator.name == "Дренажи")
    )

    item = add_fluid_indicator(
        report_patient,
        indicator.id,
    )

    item.value = 350

    second_patient = create_patient(
        full_name="Второй пациент",
        birth_date=date(1990, 1, 1),
        diagnosis="Второй диагноз",
        admission_date=date(2026, 11, 30),
    )

    add_patient_to_report(
        morning_report,
        second_patient,
    )

    db.session.commit()

    document = Document(export_morning_report(morning_report))

    table = document.tables[0]

    assert len(table.rows) == 25

    assert table.rows[12].cells[6].text == "Дренажи"
    assert table.rows[12].cells[7].text == "350"

    assert "2. Второй пациент" in table.rows[13].cells[0].text


def test_export_empty_report(patient):
    deactivate_patient(patient)

    report = create_report(
        report_date=date(2026, 11, 30),
        initial_count=0,
        admitted=0,
        transferred=0,
        deceased=0,
    )

    document = Document(export_morning_report(report))

    assert len(document.tables) == 0
    assert "состоит – 0" in document.paragraphs[0].text


def test_export_deceased_patients(morning_report):
    morning_report.deceased_patients = "Тестовая запись об умершем пациенте."

    document = Document(export_morning_report(morning_report))

    paragraphs = [paragraph.text for paragraph in document.paragraphs]

    assert "Умершие пациенты:" in paragraphs

    assert "Тестовая запись об умершем пациенте." in paragraphs


def test_export_deceased_heading_is_bold(morning_report):
    morning_report.deceased_patients = "Тестовая запись"

    document = Document(export_morning_report(morning_report))

    heading = next(
        paragraph
        for paragraph in document.paragraphs
        if paragraph.text == "Умершие пациенты:"
    )

    assert heading.runs[0].bold is True


def test_export_without_deceased_patients(morning_report):
    morning_report.deceased_patients = ""

    document = Document(export_morning_report(morning_report))

    assert "Умершие пациенты:" not in get_document_text(document)


def test_export_does_not_modify_template(morning_report):
    original_content = TEMPLATE_PATH.read_bytes()

    export_morning_report(morning_report)

    assert TEMPLATE_PATH.read_bytes() == original_content


def test_repeated_export_preserves_content(morning_report):
    first_document = Document(export_morning_report(morning_report))

    second_document = Document(export_morning_report(morning_report))

    assert get_document_text(first_document) == get_document_text(second_document)

    assert len(first_document.tables[0].rows) == len(second_document.tables[0].rows)
