from datetime import date

import pytest

from app.extensions import db
from morning_report.models import MorningReportPatient, Patient
from morning_report.services.patient_service import (
    activate_patient,
    create_patient,
    deactivate_patient,
    delete_patient,
    get_patient,
    get_patients,
    update_patient,
)


def test_create_patient(app_context):
    patient = create_patient(
        full_name="  Тестовый Пациент  ",
        birth_date=date(1980, 5, 15),
        diagnosis="  Тестовый диагноз  ",
        admission_date=date(2026, 11, 28),
    )

    assert patient.id is not None
    assert patient.full_name == "Тестовый Пациент"
    assert patient.diagnosis == "Тестовый диагноз"
    assert patient.birth_date == date(1980, 5, 15)
    assert patient.admission_date == date(2026, 11, 28)
    assert patient.is_active is True


def test_get_patient(patient):
    assert get_patient(patient.id) == patient


def test_get_nonexistent_patient(app_context):
    assert get_patient(999999) is None


def test_update_patient(patient):
    updated_patient = update_patient(
        patient=patient,
        full_name="Изменённое имя",
        birth_date=date(1985, 6, 10),
        diagnosis="Изменённый диагноз",
        admission_date=date(2026, 11, 29),
    )

    assert updated_patient.id == patient.id
    assert updated_patient.full_name == "Изменённое имя"
    assert updated_patient.birth_date == date(1985, 6, 10)
    assert updated_patient.diagnosis == "Изменённый диагноз"
    assert updated_patient.admission_date == date(2026, 11, 29)


def test_deactivate_patient(patient):
    deactivate_patient(patient)

    assert patient.is_active is False
    assert patient not in get_patients()


def test_activate_patient(patient):
    deactivate_patient(patient)
    activate_patient(patient)

    assert patient.is_active is True
    assert patient in get_patients()


def test_get_all_patients(patient):
    deactivate_patient(patient)

    assert patient in get_patients(active_only=False)


def test_delete_active_patient(patient):
    patient_id = patient.id

    with pytest.raises(ValueError):
        delete_patient(patient)

    assert db.session.get(Patient, patient_id) is not None


def test_delete_archived_patient(patient):
    patient_id = patient.id

    deactivate_patient(patient)
    delete_patient(patient)

    assert db.session.get(Patient, patient_id) is None


def test_delete_patient_preserves_report(patient, report_patient):
    patient_id = patient.id
    report_patient_id = report_patient.id
    full_name = report_patient.full_name
    diagnosis = report_patient.diagnosis

    deactivate_patient(patient)
    delete_patient(patient)

    saved_patient = db.session.get(
        MorningReportPatient,
        report_patient_id,
    )

    assert db.session.get(Patient, patient_id) is None
    assert saved_patient is not None
    assert saved_patient.patient_id is None
    assert saved_patient.full_name == full_name
    assert saved_patient.diagnosis == diagnosis


@pytest.mark.parametrize(
    ("on_date", "expected_age"),
    [
        (date(2026, 5, 14), 45),
        (date(2026, 5, 15), 46),
        (date(2026, 5, 16), 46),
    ],
)
def test_patient_age(patient, on_date, expected_age):
    assert patient.get_age(on_date) == expected_age
