from datetime import date

import pytest
from sqlalchemy import select

from app.extensions import db
from morning_report.models import FluidBalanceIndicator
from morning_report.services.fluid_balance_service import (
    add_fluid_indicator,
)
from morning_report.services.laboratory_service import (
    save_lab_results,
)
from morning_report.services.presentation_service import (
    build_additional_column,
    build_fluid_column,
    build_indicator_column,
    build_patient_table,
    get_laboratory_values,
    get_patient_age,
)


@pytest.mark.parametrize(
    ("report_date", "expected"),
    [
        (date(2026, 5, 14), 45),
        (date(2026, 5, 15), 46),
        (date(2026, 5, 16), 46),
    ],
)
def test_get_patient_age(report_patient, report_date, expected):
    assert get_patient_age(report_patient, report_date) == expected


def test_get_empty_laboratory_values(report_patient):
    assert (
        get_laboratory_values(
            report_patient,
            date(2026, 11, 30),
        )
        == {}
    )


def test_get_laboratory_values(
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

    values = get_laboratory_values(
        report_patient,
        date(2026, 11, 30),
    )

    assert values == {
        "HGB": "120",
        "CREA": "150 (29.11)",
    }


def test_build_indicator_column():
    indicators = (
        ("HGB", "Гемоглобин"),
        ("RBC", "Эритроциты"),
        ("WBC", "Лейкоциты"),
    )

    values = {
        "HGB": "120",
        "WBC": "10,5",
    }

    assert build_indicator_column(indicators, values) == [
        ("Гемоглобин", "120"),
        ("Эритроциты", ""),
        ("Лейкоциты", "10,5"),
    ]


def test_build_empty_fluid_column(report_patient):
    assert build_fluid_column(report_patient) == [
        ("ВВЕДЕНО", ""),
        ("ВЫДЕЛЕНО", ""),
        ("ДИУРЕЗ", ""),
    ]


def test_build_fluid_column_with_values(report_patient):
    values = {
        "ВВЕДЕНО": 2500,
        "ДИУРЕЗ": 1800,
        "ВЫДЕЛЕНО": 2100,
    }

    for item in report_patient.fluid_balances:
        item.value = values[item.name]

    assert build_fluid_column(report_patient) == [
        ("ВВЕДЕНО", "2500"),
        ("ВЫДЕЛЕНО", "2100"),
        ("ДИУРЕЗ", "1800"),
    ]


def test_build_fluid_column_preserves_zero(report_patient):
    item = next(item for item in report_patient.fluid_balances if item.name == "ДИУРЕЗ")

    item.value = 0

    assert ("ДИУРЕЗ", "0") in build_fluid_column(report_patient)


def test_build_fluid_column_with_additional_indicator(
    report_patient,
):
    indicator = db.session.scalar(
        select(FluidBalanceIndicator).where(
            FluidBalanceIndicator.name == "Дренажи"
        )
    )

    item = add_fluid_indicator(
        report_patient,
        indicator.id,
    )

    item.value = 350

    assert build_fluid_column(report_patient) == [
        ("ВВЕДЕНО", ""),
        ("ВЫДЕЛЕНО", ""),
        ("ДИУРЕЗ", ""),
        ("Дренажи", "350"),
    ]


def test_build_additional_column(report_patient):
    values = {
        "ALB": "25,5",
        "CRP": "150",
    }

    rows = build_additional_column(
        report_patient,
        values,
    )

    assert rows == [
        ("Альбумин", "25,5"),
        ("СРБ", "150"),
        ("Прокальцитонин", ""),
        ("Кальций", ""),
        ("Тропонин", ""),
        ("", ""),
        ("", ""),
        ("ВВЕДЕНО", ""),
        ("ВЫДЕЛЕНО", ""),
        ("ДИУРЕЗ", ""),
    ]


def test_build_patient_table_dimensions(report_patient):
    rows = build_patient_table(
        report_patient,
        date(2026, 11, 30),
    )

    assert len(rows) == 10
    assert all(len(row) == 8 for row in rows)


def test_build_patient_table_first_row(report_patient):
    rows = build_patient_table(
        report_patient,
        date(2026, 11, 30),
    )

    assert rows[0] == [
        "Гемоглобин",
        "",
        "АЧТВ",
        "",
        "Общий белок",
        "",
        "Альбумин",
        "",
    ]


def test_build_patient_table_empty_values(report_patient):
    rows = build_patient_table(
        report_patient,
        date(2026, 11, 30),
    )

    assert all(row[index] == "" for row in rows for index in (1, 3, 5, 7))


def test_build_patient_table_fluid_positions(report_patient):
    rows = build_patient_table(
        report_patient,
        date(2026, 11, 30),
    )

    assert rows[7][6] == "ВВЕДЕНО"
    assert rows[8][6] == "ВЫДЕЛЕНО"
    assert rows[9][6] == "ДИУРЕЗ"
    

def test_build_patient_table_coagulogram_padding(
    report_patient,
):
    rows = build_patient_table(
        report_patient,
        date(2026, 11, 30),
    )

    for row in rows[6:]:
        assert row[2:4] == ["", ""]


def test_build_patient_table_with_laboratory_results(
    report_patient,
    laboratory_indicators,
):
    save_lab_results(
        report_patient,
        (
            "Дата завершения заказа: 29.11.2026 08:00\n"
            "Креатинин - 150 мкмоль/л;\n"
            "Дата завершения заказа: 30.11.2026 08:00\n"
            "Гемоглобин - 120 г/л;\n"
            "Лейкоциты - 10.25 10^9/л;\n"
            "Общий белок - 74.25 г/л;"
        ),
    )

    rows = build_patient_table(
        report_patient,
        date(2026, 11, 30),
    )

    assert rows[0][0:2] == ["Гемоглобин", "120"]
    assert rows[4][0:2] == ["Лейкоциты", "10,3"]
    assert rows[0][4:6] == ["Общий белок", "74,3"]
    assert rows[7][4:6] == [
        "Креатинин",
        "150 (29.11)",
    ]


def test_build_patient_table_extends_rows(report_patient):
    indicator = db.session.scalar(
        select(FluidBalanceIndicator).where(FluidBalanceIndicator.name == "Дренажи")
    )

    item = add_fluid_indicator(
        report_patient,
        indicator.id,
    )

    item.value = 350

    rows = build_patient_table(
        report_patient,
        date(2026, 11, 30),
    )

    assert len(rows) == 11

    assert rows[10] == [
        "",
        "",
        "",
        "",
        "",
        "",
        "Дренажи",
        "350",
    ]


def test_build_patient_table_with_multiple_extra_indicators(
    report_patient,
):
    values = {
        "Дренажи": 350,
        "Рвота": 200,
        "Стул": 100,
    }

    for name, value in values.items():
        indicator = db.session.scalar(
            select(FluidBalanceIndicator).where(FluidBalanceIndicator.name == name)
        )

        item = add_fluid_indicator(
            report_patient,
            indicator.id,
        )

        item.value = value

    rows = build_patient_table(
        report_patient,
        date(2026, 11, 30),
    )

    assert len(rows) == 13
    assert all(len(row) == 8 for row in rows)

    assert rows[10][6:8] == ["Дренажи", "350"]
    assert rows[11][6:8] == ["Рвота", "200"]
    assert rows[12][6:8] == ["Стул", "100"]
