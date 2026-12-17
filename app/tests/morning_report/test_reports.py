from datetime import date

import pytest

from app.extensions import db
from morning_report.models import MorningReport, MorningReportPatient
from morning_report.services.patient_service import (
    create_patient,
    deactivate_patient,
    update_patient,
)
from morning_report.services.report_service import (
    add_patient_to_report,
    create_report,
    delete_report,
    get_available_patients,
    get_report,
    get_report_by_date,
    get_report_patient,
    get_reports,
    remove_report_patient,
    update_report,
    update_report_patient,
)


def test_create_report(morning_report, patient):
    assert morning_report.id is not None
    assert morning_report.report_date == date(2026, 11, 30)
    assert morning_report.current_count == 1
    assert len(morning_report.patients) == 1
    assert morning_report.patients[0].patient_id == patient.id


def test_report_current_count(app_context):
    report = MorningReport(
        initial_count=8,
        admitted=3,
        transferred=2,
        deceased=1,
    )

    assert report.current_count == 8


def test_get_report(morning_report):
    assert get_report(morning_report.id) == morning_report


def test_get_nonexistent_report(app_context):
    assert get_report(999999) is None


def test_get_report_by_date(morning_report):
    assert get_report_by_date(morning_report.report_date) == morning_report


def test_get_reports_order(morning_report):
    new_report = create_report(
        report_date=date(2026, 12, 1),
        initial_count=1,
        admitted=0,
        transferred=0,
        deceased=0,
    )

    assert get_reports() == [new_report, morning_report]


def test_create_report_excludes_archived_patient(
    patient,
    fluid_indicators,
):
    deactivate_patient(patient)

    report = create_report(
        report_date=date(2026, 11, 30),
        initial_count=0,
        admitted=0,
        transferred=0,
        deceased=0,
    )

    assert len(report.patients) == 0


def test_create_report_excludes_future_admission(
    patient,
    fluid_indicators,
):
    patient.admission_date = date(2026, 12, 1)
    db.session.commit()

    report = create_report(
        report_date=date(2026, 11, 30),
        initial_count=0,
        admitted=0,
        transferred=0,
        deceased=0,
    )

    assert len(report.patients) == 0


def test_report_preserves_patient_snapshot(
    patient,
    report_patient,
):
    original_name = patient.full_name
    original_diagnosis = patient.diagnosis

    update_patient(
        patient=patient,
        full_name="Новое имя",
        birth_date=patient.birth_date,
        diagnosis="Новый диагноз",
        admission_date=patient.admission_date,
    )

    assert report_patient.full_name == original_name
    assert report_patient.diagnosis == original_diagnosis


def test_update_report(morning_report):
    updated_report = update_report(
        report=morning_report,
        report_date=date(2026, 12, 1),
        initial_count=8,
        admitted=3,
        transferred=2,
        deceased=1,
        deceased_patients="Тестовая запись",
    )

    assert updated_report.id == morning_report.id
    assert updated_report.report_date == date(2026, 12, 1)
    assert updated_report.initial_count == 8
    assert updated_report.admitted == 3
    assert updated_report.transferred == 2
    assert updated_report.deceased == 1
    assert updated_report.current_count == 8
    assert updated_report.deceased_patients == "Тестовая запись"


def test_add_patient_to_report(morning_report):
    new_patient = create_patient(
        full_name="Второй пациент",
        birth_date=date(1990, 1, 1),
        diagnosis="Тестовый диагноз",
        admission_date=date(2026, 11, 30),
    )

    report_patient = add_patient_to_report(
        morning_report,
        new_patient,
    )
    db.session.commit()

    assert len(morning_report.patients) == 2
    assert report_patient.patient_id == new_patient.id
    assert report_patient.position == 2


def test_cannot_add_duplicate_patient(
    morning_report,
    patient,
):
    with pytest.raises(ValueError):
        add_patient_to_report(morning_report, patient)

    assert len(morning_report.patients) == 1


def test_get_available_patients(morning_report, patient):
    new_patient = create_patient(
        full_name="Новый пациент",
        birth_date=date(1990, 1, 1),
        diagnosis="Тестовый диагноз",
        admission_date=date(2026, 11, 30),
    )

    available_patients = get_available_patients(morning_report)

    assert new_patient in available_patients
    assert patient not in available_patients


def test_get_report_patient(morning_report, report_patient):
    assert (
        get_report_patient(
            morning_report,
            report_patient.id,
        )
        == report_patient
    )


def test_get_patient_from_another_report(
    morning_report,
    report_patient,
):
    another_report = create_report(
        report_date=date(2026, 12, 1),
        initial_count=1,
        admitted=0,
        transferred=0,
        deceased=0,
    )

    assert (
        get_report_patient(
            another_report,
            report_patient.id,
        )
        is None
    )


def test_update_report_patient(patient, report_patient):
    original_name = patient.full_name
    original_diagnosis = patient.diagnosis

    update_report_patient(
        report_patient=report_patient,
        full_name="Изменённое имя",
        birth_date=date(1985, 1, 1),
        diagnosis="Изменённый диагноз",
        admission_date=date(2026, 11, 29),
    )

    assert report_patient.full_name == "Изменённое имя"
    assert report_patient.birth_date == date(1985, 1, 1)
    assert report_patient.diagnosis == "Изменённый диагноз"
    assert report_patient.admission_date == date(2026, 11, 29)

    assert patient.full_name == original_name
    assert patient.diagnosis == original_diagnosis


def test_remove_report_patient(
    morning_report,
    patient,
    report_patient,
):
    report_patient_id = report_patient.id

    remove_report_patient(report_patient)

    assert (
        db.session.get(
            MorningReportPatient,
            report_patient_id,
        )
        is None
    )

    assert len(morning_report.patients) == 0
    assert patient.is_active is True


def test_delete_report(morning_report, patient, report_patient):
    report_id = morning_report.id
    report_patient_id = report_patient.id

    delete_report(morning_report)

    assert get_report(report_id) is None
    assert (
        db.session.get(
            MorningReportPatient,
            report_patient_id,
        )
        is None
    )

    assert patient.is_active is True
