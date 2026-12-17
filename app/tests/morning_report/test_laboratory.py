from datetime import date, datetime

import pytest

from app.extensions import db
from morning_report.models import MorningReportLabResult
from morning_report.services.laboratory_service import (
    copy_previous_lab_results,
    format_lab_value,
    get_display_value,
    get_latest_results,
    save_lab_results,
)
from morning_report.services.patient_service import (
    create_patient,
    deactivate_patient,
    delete_patient,
)
from morning_report.services.report_service import (
    add_patient_to_report,
    create_report,
)


def get_results_by_code(report_patient):
    """Возвращает результаты по кодам показателей."""
    return {result.indicator.code: result for result in report_patient.lab_results}


@pytest.mark.parametrize(
    ("value", "precision", "expected"),
    [
        ("74.26", 1, "74,3"),
        ("74.25", 1, "74,3"),
        ("74,24", 1, "74,2"),
        ("150.4", 0, "150"),
        ("150.5", 0, "151"),
        ("74", 1, "74,0"),
        ("74.256", None, "74,256"),
        ("-74.25", 1, "-74,3"),
        ("> 5.256", 1, "> 5,3"),
        ("< 5.256", 1, "< 5,3"),
        ("≥ 5.256", 1, "≥ 5,3"),
        ("≤ 5.256", 1, "≤ 5,3"),
        ("  74.26  ", 1, "74,3"),
        ("не определено", 1, "не определено"),
    ],
)
def test_format_lab_value(value, precision, expected):
    assert format_lab_value(value, precision) == expected


def test_get_latest_results(laboratory_indicators):
    source_text = (
        "Дата завершения заказа: 30.11.2026 08:00\n"
        "Гемоглобин - 120 г/л;\n"
        "Дата завершения заказа: 29.11.2026 08:00\n"
        "Гемоглобин - 110 г/л;\n"
        "Креатинин - 150 мкмоль/л;"
    )

    results = get_latest_results(
        source_text,
        date(2026, 11, 30),
    )

    hgb_id = laboratory_indicators["HGB"].id
    crea_id = laboratory_indicators["CREA"].id

    assert len(results) == 2

    assert results[hgb_id]["value"] == "120"
    assert results[hgb_id]["result_datetime"] == datetime(2026, 11, 30, 8, 0)

    assert results[crea_id]["value"] == "150"
    assert results[crea_id]["result_datetime"] == datetime(2026, 11, 29, 8, 0)


def test_get_latest_results_same_day(laboratory_indicators):
    source_text = (
        "Дата завершения заказа: 30.11.2026 12:00\n"
        "Гемоглобин - 130 г/л;\n"
        "Дата завершения заказа: 30.11.2026 08:00\n"
        "Гемоглобин - 120 г/л;"
    )

    results = get_latest_results(
        source_text,
        date(2026, 11, 30),
    )

    hgb_id = laboratory_indicators["HGB"].id

    assert results[hgb_id]["value"] == "130"
    assert results[hgb_id]["result_datetime"].hour == 12


def test_get_latest_results_ignores_future_dates(
    laboratory_indicators,
):
    source_text = (
        "Дата завершения заказа: 01.12.2026 08:00\n"
        "Гемоглобин - 140 г/л;\n"
        "Дата завершения заказа: 30.11.2026 08:00\n"
        "Гемоглобин - 120 г/л;"
    )

    results = get_latest_results(
        source_text,
        date(2026, 11, 30),
    )

    hgb_id = laboratory_indicators["HGB"].id

    assert results[hgb_id]["value"] == "120"


def test_get_latest_results_empty_text(laboratory_indicators):
    assert (
        get_latest_results(
            "",
            date(2026, 11, 30),
        )
        == {}
    )


def test_get_latest_results_unknown_indicator(
    laboratory_indicators,
):
    source_text = (
        "Дата завершения заказа: 30.11.2026 08:00\nНеизвестный показатель - 100;"
    )

    assert (
        get_latest_results(
            source_text,
            date(2026, 11, 30),
        )
        == {}
    )


def test_get_latest_results_by_alias(laboratory_indicators):
    source_text = "Дата завершения заказа: 30.11.2026 08:00\nHGB - 120 г/л;"

    results = get_latest_results(
        source_text,
        date(2026, 11, 30),
    )

    hgb_id = laboratory_indicators["HGB"].id

    assert results[hgb_id]["value"] == "120"


def test_save_lab_results(
    report_patient,
    laboratory_indicators,
):
    source_text = (
        "Дата завершения заказа: 30.11.2026 08:00\n"
        "Гемоглобин - 120 г/л;\n"
        "Общий белок - 74.25 г/л;"
    )

    statistics = save_lab_results(
        report_patient,
        source_text,
    )

    results = get_results_by_code(report_patient)

    assert statistics == {
        "added": 2,
        "updated": 0,
        "skipped": 0,
    }

    assert len(results) == 2
    assert results["HGB"].value == "120"
    assert results["TP"].value == "74,3"


def test_save_lab_results_no_duplicates(
    report_patient,
    laboratory_indicators,
):
    source_text = "Дата завершения заказа: 30.11.2026 08:00\nГемоглобин - 120 г/л;"

    save_lab_results(report_patient, source_text)

    statistics = save_lab_results(
        report_patient,
        source_text,
    )

    assert statistics == {
        "added": 0,
        "updated": 0,
        "skipped": 1,
    }

    assert len(report_patient.lab_results) == 1


def test_save_lab_results_updates_newer_result(
    report_patient,
    laboratory_indicators,
):
    save_lab_results(
        report_patient,
        ("Дата завершения заказа: 29.11.2026 08:00\nГемоглобин - 110 г/л;"),
    )

    statistics = save_lab_results(
        report_patient,
        ("Дата завершения заказа: 30.11.2026 08:00\nГемоглобин - 120 г/л;"),
    )

    result = get_results_by_code(report_patient)["HGB"]

    assert statistics == {
        "added": 0,
        "updated": 1,
        "skipped": 0,
    }

    assert len(report_patient.lab_results) == 1
    assert result.value == "120"
    assert result.result_datetime == datetime(2026, 11, 30, 8, 0)


def test_save_lab_results_ignores_older_result(
    report_patient,
    laboratory_indicators,
):
    save_lab_results(
        report_patient,
        ("Дата завершения заказа: 30.11.2026 08:00\nГемоглобин - 120 г/л;"),
    )

    statistics = save_lab_results(
        report_patient,
        ("Дата завершения заказа: 29.11.2026 08:00\nГемоглобин - 110 г/л;"),
    )

    result = get_results_by_code(report_patient)["HGB"]

    assert statistics == {
        "added": 0,
        "updated": 0,
        "skipped": 1,
    }

    assert result.value == "120"


def test_save_lab_results_ignores_future_results(
    report_patient,
    laboratory_indicators,
):
    statistics = save_lab_results(
        report_patient,
        ("Дата завершения заказа: 01.12.2026 08:00\nГемоглобин - 120 г/л;"),
    )

    assert statistics == {
        "added": 0,
        "updated": 0,
        "skipped": 0,
    }

    assert len(report_patient.lab_results) == 0


def test_save_lab_results_preserves_other_indicators(
    report_patient,
    laboratory_indicators,
):
    save_lab_results(
        report_patient,
        (
            "Дата завершения заказа: 29.11.2026 08:00\n"
            "Гемоглобин - 110 г/л;\n"
            "Креатинин - 150 мкмоль/л;"
        ),
    )

    save_lab_results(
        report_patient,
        ("Дата завершения заказа: 30.11.2026 08:00\nГемоглобин - 120 г/л;"),
    )

    results = get_results_by_code(report_patient)

    assert len(results) == 2
    assert results["HGB"].value == "120"
    assert results["CREA"].value == "150"


def test_get_display_value_without_result():
    assert (
        get_display_value(
            None,
            date(2026, 11, 30),
        )
        == ""
    )


def test_get_display_value_current_date():
    result = MorningReportLabResult(
        value="120",
        result_datetime=datetime(2026, 11, 30, 8, 0),
    )

    assert (
        get_display_value(
            result,
            date(2026, 11, 30),
        )
        == "120"
    )


def test_get_display_value_previous_date():
    result = MorningReportLabResult(
        value="120",
        result_datetime=datetime(2026, 11, 29, 8, 0),
    )

    assert (
        get_display_value(
            result,
            date(2026, 11, 30),
        )
        == "120 (29.11)"
    )


def test_create_report_copies_previous_lab_results(
    report_patient,
    laboratory_indicators,
):
    save_lab_results(
        report_patient,
        (
            "Дата завершения заказа: 30.11.2026 08:00\n"
            "Гемоглобин - 120 г/л;\n"
            "Креатинин - 150 мкмоль/л;"
        ),
    )

    new_report = create_report(
        report_date=date(2026, 12, 1),
        initial_count=1,
        admitted=0,
        transferred=0,
        deceased=0,
    )

    new_patient = new_report.patients[0]
    results = get_results_by_code(new_patient)

    assert len(results) == 2
    assert results["HGB"].value == "120"
    assert results["CREA"].value == "150"

    assert results["HGB"].result_datetime == datetime(2026, 11, 30, 8, 0)

    assert (
        get_display_value(
            results["HGB"],
            new_report.report_date,
        )
        == "120 (30.11)"
    )


def test_copy_latest_results_from_multiple_reports(
    report_patient,
    laboratory_indicators,
):
    save_lab_results(
        report_patient,
        (
            "Дата завершения заказа: 30.11.2026 08:00\n"
            "Гемоглобин - 120 г/л;\n"
            "Креатинин - 150 мкмоль/л;"
        ),
    )

    second_report = create_report(
        report_date=date(2026, 12, 1),
        initial_count=1,
        admitted=0,
        transferred=0,
        deceased=0,
    )

    save_lab_results(
        second_report.patients[0],
        ("Дата завершения заказа: 01.12.2026 08:00\nГемоглобин - 130 г/л;"),
    )

    third_report = create_report(
        report_date=date(2026, 12, 2),
        initial_count=1,
        admitted=0,
        transferred=0,
        deceased=0,
    )

    results = get_results_by_code(third_report.patients[0])

    assert results["HGB"].value == "130"
    assert results["CREA"].value == "150"

    assert results["HGB"].result_datetime.date() == date(2026, 12, 1)

    assert results["CREA"].result_datetime.date() == date(2026, 11, 30)


def test_copy_results_does_not_create_duplicates(
    report_patient,
    laboratory_indicators,
):
    save_lab_results(
        report_patient,
        ("Дата завершения заказа: 30.11.2026 08:00\nГемоглобин - 120 г/л;"),
    )

    new_report = create_report(
        report_date=date(2026, 12, 1),
        initial_count=1,
        admitted=0,
        transferred=0,
        deceased=0,
    )

    new_patient = new_report.patients[0]

    copied = copy_previous_lab_results(
        report_patient=new_patient,
        patient_id=new_patient.patient_id,
        report_date=new_report.report_date,
    )

    assert copied == 0
    assert len(new_patient.lab_results) == 1


def test_update_new_report_preserves_previous_results(
    report_patient,
    laboratory_indicators,
):
    save_lab_results(
        report_patient,
        ("Дата завершения заказа: 30.11.2026 08:00\nГемоглобин - 120 г/л;"),
    )

    new_report = create_report(
        report_date=date(2026, 12, 1),
        initial_count=1,
        admitted=0,
        transferred=0,
        deceased=0,
    )

    new_patient = new_report.patients[0]

    save_lab_results(
        new_patient,
        ("Дата завершения заказа: 01.12.2026 08:00\nГемоглобин - 130 г/л;"),
    )

    old_results = get_results_by_code(report_patient)
    new_results = get_results_by_code(new_patient)

    assert old_results["HGB"].value == "120"
    assert new_results["HGB"].value == "130"
    assert old_results["HGB"].id != new_results["HGB"].id


def test_lab_results_are_isolated_between_patients(
    morning_report,
    report_patient,
    laboratory_indicators,
):
    second_patient = create_patient(
        full_name="Второй пациент",
        birth_date=date(1990, 1, 1),
        diagnosis="Тестовый диагноз",
        admission_date=date(2026, 11, 30),
    )

    second_report_patient = add_patient_to_report(
        morning_report,
        second_patient,
    )

    db.session.commit()

    save_lab_results(
        report_patient,
        ("Дата завершения заказа: 30.11.2026 08:00\nГемоглобин - 120 г/л;"),
    )

    save_lab_results(
        second_report_patient,
        ("Дата завершения заказа: 30.11.2026 08:00\nГемоглобин - 90 г/л;"),
    )

    new_report = create_report(
        report_date=date(2026, 12, 1),
        initial_count=2,
        admitted=0,
        transferred=0,
        deceased=0,
    )

    patients = {item.patient_id: item for item in new_report.patients}

    first_results = get_results_by_code(patients[report_patient.patient_id])

    second_results = get_results_by_code(patients[second_patient.id])

    assert first_results["HGB"].value == "120"
    assert second_results["HGB"].value == "90"


def test_delete_patient_preserves_lab_results(
    patient,
    report_patient,
    laboratory_indicators,
):
    save_lab_results(
        report_patient,
        ("Дата завершения заказа: 30.11.2026 08:00\nГемоглобин - 120 г/л;"),
    )

    result_id = report_patient.lab_results[0].id
    report_patient_id = report_patient.id

    deactivate_patient(patient)
    delete_patient(patient)

    result = db.session.get(
        MorningReportLabResult,
        result_id,
    )

    assert result is not None
    assert result.value == "120"
    assert result.report_patient_id == report_patient_id
    assert report_patient.patient_id is None
