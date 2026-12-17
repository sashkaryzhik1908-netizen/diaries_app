from datetime import date
from io import BytesIO

import pytest
from docx import Document

from app.extensions import db
from morning_report.models import (
    FluidBalance,
    FluidBalanceIndicator,
    MorningReport,
    MorningReportLabResult,
    MorningReportPatient,
    Patient,
)
from morning_report.services.report_service import create_report

BASE_URL = "/morning-reports"


def patient_data(**kwargs):
    """Возвращает данные формы пациента."""

    data = {
        "full_name": "Новый Пациент",
        "birth_date": "1985-06-15",
        "diagnosis": "Новый диагноз",
        "admission_date": "2026-11-28",
    }

    data.update(kwargs)

    return data


def report_data(**kwargs):
    """Возвращает данные формы сводки."""

    data = {
        "report_date": "2026-11-30",
        "initial_count": "1",
        "admitted": "0",
        "transferred": "0",
        "deceased": "0",
        "deceased_patients": "",
    }

    data.update(kwargs)

    return data


def report_patient_url(report, patient):
    """Возвращает базовый URL пациента внутри сводки."""

    return f"{BASE_URL}/{report.id}/patients/{patient.id}"


def test_patient_create_route(auth_client):
    response = auth_client.post(
        f"{BASE_URL}/patients/create/",
        data=patient_data(),
    )

    assert response.status_code == 302

    patient = Patient.query.one()

    assert patient.full_name == "Новый Пациент"
    assert patient.birth_date == date(1985, 6, 15)
    assert patient.diagnosis == "Новый диагноз"
    assert patient.admission_date == date(2026, 11, 28)
    assert patient.is_active is True


def test_patient_create_route_invalid_data(auth_client):
    response = auth_client.post(
        f"{BASE_URL}/patients/create/",
        data=patient_data(full_name=""),
    )

    assert response.status_code == 200
    assert Patient.query.count() == 0


def test_patient_edit_route(auth_client, patient):
    response = auth_client.post(
        f"{BASE_URL}/patients/{patient.id}/edit/",
        data=patient_data(
            full_name="Изменённый Пациент",
            diagnosis="Изменённый диагноз",
        ),
    )

    assert response.status_code == 302

    db.session.refresh(patient)

    assert patient.full_name == "Изменённый Пациент"
    assert patient.diagnosis == "Изменённый диагноз"


def test_patient_edit_route_invalid_data(
    auth_client,
    patient,
):
    original_name = patient.full_name

    response = auth_client.post(
        f"{BASE_URL}/patients/{patient.id}/edit/",
        data=patient_data(full_name=""),
    )

    assert response.status_code == 200

    db.session.refresh(patient)

    assert patient.full_name == original_name


def test_patient_deactivate_route(auth_client, patient):
    response = auth_client.post(f"{BASE_URL}/patients/{patient.id}/deactivate/")

    assert response.status_code == 302

    db.session.refresh(patient)

    assert patient.is_active is False


def test_patient_activate_route(auth_client, patient):
    patient.is_active = False
    db.session.commit()

    response = auth_client.post(f"{BASE_URL}/patients/{patient.id}/activate/")

    assert response.status_code == 302

    db.session.refresh(patient)

    assert patient.is_active is True


def test_patient_delete_route(auth_client, patient):
    patient.is_active = False
    db.session.commit()

    patient_id = patient.id

    response = auth_client.post(f"{BASE_URL}/patients/{patient_id}/delete/")

    assert response.status_code == 302
    assert db.session.get(Patient, patient_id) is None


def test_patient_delete_route_rejects_active_patient(
    auth_client,
    patient,
):
    patient_id = patient.id

    response = auth_client.post(f"{BASE_URL}/patients/{patient_id}/delete/")

    assert response.status_code == 302
    assert db.session.get(Patient, patient_id) is not None


def test_active_patient_list(auth_client, patient):
    response = auth_client.get(f"{BASE_URL}/patients/")

    assert response.status_code == 200
    assert patient.full_name.encode() in response.data


def test_archived_patient_hidden_from_active_list(
    auth_client,
    patient,
):
    patient.is_active = False
    db.session.commit()

    response = auth_client.get(f"{BASE_URL}/patients/")

    assert response.status_code == 200
    assert patient.full_name.encode() not in response.data


def test_archived_patient_list(auth_client, patient):
    patient.is_active = False
    db.session.commit()

    response = auth_client.get(f"{BASE_URL}/patients/archive/")

    assert response.status_code == 200
    assert patient.full_name.encode() in response.data


def test_report_create_route(
    auth_client,
    patient,
    fluid_indicators,
):
    response = auth_client.post(
        f"{BASE_URL}/create/",
        data=report_data(),
    )

    assert response.status_code == 302

    report = MorningReport.query.one()

    assert report.report_date == date(2026, 11, 30)
    assert report.current_count == 1
    assert len(report.patients) == 1
    assert report.patients[0].patient_id == patient.id

    assert response.location.endswith(f"{BASE_URL}/{report.id}/")


def test_report_create_route_invalid_data(auth_client):
    response = auth_client.post(
        f"{BASE_URL}/create/",
        data=report_data(initial_count="-1"),
    )

    assert response.status_code == 200
    assert MorningReport.query.count() == 0


def test_report_create_route_duplicate_date(
    auth_client,
    morning_report,
):
    response = auth_client.post(
        f"{BASE_URL}/create/",
        data=report_data(),
    )

    assert response.status_code == 200
    assert MorningReport.query.count() == 1


def test_report_detail_route(
    auth_client,
    morning_report,
    report_patient,
):
    response = auth_client.get(f"{BASE_URL}/{morning_report.id}/")

    assert response.status_code == 200
    assert report_patient.full_name.encode() in response.data
    assert report_patient.diagnosis.encode() in response.data


def test_report_edit_route(auth_client, morning_report):
    response = auth_client.post(
        f"{BASE_URL}/{morning_report.id}/edit/",
        data=report_data(
            initial_count="8",
            admitted="3",
            transferred="2",
            deceased="1",
            deceased_patients="Тестовая запись",
        ),
    )

    assert response.status_code == 302

    db.session.refresh(morning_report)

    assert morning_report.initial_count == 8
    assert morning_report.admitted == 3
    assert morning_report.transferred == 2
    assert morning_report.deceased == 1
    assert morning_report.current_count == 8
    assert morning_report.deceased_patients == "Тестовая запись"


def test_report_edit_route_invalid_data(
    auth_client,
    morning_report,
):
    original_count = morning_report.initial_count

    response = auth_client.post(
        f"{BASE_URL}/{morning_report.id}/edit/",
        data=report_data(initial_count="-1"),
    )

    assert response.status_code == 200

    db.session.refresh(morning_report)

    assert morning_report.initial_count == original_count


def test_report_delete_route(
    auth_client,
    morning_report,
    report_patient,
):
    report_id = morning_report.id
    report_patient_id = report_patient.id
    patient_id = report_patient.patient_id

    response = auth_client.post(f"{BASE_URL}/{report_id}/delete/")

    assert response.status_code == 302

    assert db.session.get(MorningReport, report_id) is None

    assert (
        db.session.get(
            MorningReportPatient,
            report_patient_id,
        )
        is None
    )

    assert db.session.get(Patient, patient_id) is not None


def test_report_detail_displays_deceased_patients(
    auth_client,
    morning_report,
):
    morning_report.deceased_patients = "Тестовая запись"
    db.session.commit()

    response = auth_client.get(f"{BASE_URL}/{morning_report.id}/")

    assert response.status_code == 200
    assert "Тестовая запись".encode() in response.data


def test_report_patient_add_route(
    auth_client,
    morning_report,
):
    patient = Patient(
        full_name="Дополнительный Пациент",
        birth_date=date(1970, 1, 1),
        diagnosis="Тестовый диагноз",
        admission_date=date(2026, 11, 29),
        is_active=True,
    )

    db.session.add(patient)
    db.session.commit()

    response = auth_client.post(
        f"{BASE_URL}/{morning_report.id}/patients/add/",
        data={"patient_id": str(patient.id)},
    )

    assert response.status_code == 302

    db.session.refresh(morning_report)

    assert len(morning_report.patients) == 2

    assert any(item.patient_id == patient.id for item in morning_report.patients)


def test_report_patient_add_route_rejects_duplicate(
    auth_client,
    morning_report,
    patient,
):
    response = auth_client.post(
        f"{BASE_URL}/{morning_report.id}/patients/add/",
        data={"patient_id": str(patient.id)},
    )

    assert response.status_code == 200

    db.session.refresh(morning_report)

    assert len(morning_report.patients) == 1


def test_report_patient_add_route_rejects_archived_patient(
    auth_client,
    morning_report,
):
    patient = Patient(
        full_name="Архивный Пациент",
        birth_date=date(1970, 1, 1),
        diagnosis="Тестовый диагноз",
        admission_date=date(2026, 11, 28),
        is_active=False,
    )

    db.session.add(patient)
    db.session.commit()

    response = auth_client.post(
        f"{BASE_URL}/{morning_report.id}/patients/add/",
        data={"patient_id": str(patient.id)},
    )

    assert response.status_code == 200

    db.session.refresh(morning_report)

    assert len(morning_report.patients) == 1


def test_report_patient_create_route(
    auth_client,
    morning_report,
):
    response = auth_client.post(
        f"{BASE_URL}/{morning_report.id}/patients/create/",
        data=patient_data(),
    )

    assert response.status_code == 302

    patient = Patient.query.filter_by(full_name="Новый Пациент").one()

    db.session.refresh(morning_report)

    assert len(morning_report.patients) == 2

    assert any(item.patient_id == patient.id for item in morning_report.patients)


def test_report_patient_create_rejects_late_admission(
    auth_client,
    morning_report,
):
    original_count = Patient.query.count()

    response = auth_client.post(
        f"{BASE_URL}/{morning_report.id}/patients/create/",
        data=patient_data(
            admission_date="2026-12-01",
        ),
    )

    assert response.status_code == 200
    assert Patient.query.count() == original_count

    db.session.refresh(morning_report)

    assert len(morning_report.patients) == 1


def test_report_patient_edit_route(
    auth_client,
    morning_report,
    report_patient,
    patient,
):
    original_name = patient.full_name
    original_diagnosis = patient.diagnosis

    url = report_patient_url(
        morning_report,
        report_patient,
    )

    response = auth_client.post(
        f"{url}/edit/",
        data=patient_data(
            full_name="Изменённый Пациент",
            diagnosis="Изменённый диагноз",
        ),
    )

    assert response.status_code == 302

    db.session.refresh(report_patient)
    db.session.refresh(patient)

    assert report_patient.full_name == "Изменённый Пациент"
    assert report_patient.diagnosis == "Изменённый диагноз"

    assert patient.full_name == original_name
    assert patient.diagnosis == original_diagnosis


def test_report_patient_edit_rejects_late_admission(
    auth_client,
    morning_report,
    report_patient,
):
    original_date = report_patient.admission_date

    url = report_patient_url(
        morning_report,
        report_patient,
    )

    response = auth_client.post(
        f"{url}/edit/",
        data=patient_data(
            admission_date="2026-12-01",
        ),
    )

    assert response.status_code == 200

    db.session.refresh(report_patient)

    assert report_patient.admission_date == original_date


def test_report_patient_delete_route(
    auth_client,
    morning_report,
    report_patient,
):
    snapshot_id = report_patient.id
    patient_id = report_patient.patient_id

    url = report_patient_url(
        morning_report,
        report_patient,
    )

    response = auth_client.post(f"{url}/delete/")

    assert response.status_code == 302

    assert (
        db.session.get(
            MorningReportPatient,
            snapshot_id,
        )
        is None
    )

    assert db.session.get(Patient, patient_id) is not None

    db.session.refresh(morning_report)

    assert len(morning_report.patients) == 0


def test_laboratory_upload_route(
    auth_client,
    morning_report,
    report_patient,
    laboratory_indicators,
):
    url = report_patient_url(
        morning_report,
        report_patient,
    )

    response = auth_client.post(
        f"{url}/laboratory/",
        data={
            "source_text": (
                "Дата завершения заказа: 30.11.2026 08:00\nГемоглобин - 120 г/л;"
            ),
        },
    )

    assert response.status_code == 302

    result = MorningReportLabResult.query.filter_by(
        report_patient_id=report_patient.id,
        indicator_id=laboratory_indicators["HGB"].id,
    ).one()

    assert result.value == "120"

    assert result.result_datetime.date() == date(2026, 11, 30)


def test_laboratory_upload_route_empty_text(
    auth_client,
    morning_report,
    report_patient,
):
    url = report_patient_url(
        morning_report,
        report_patient,
    )

    response = auth_client.post(
        f"{url}/laboratory/",
        data={"source_text": ""},
    )

    assert response.status_code == 200
    assert MorningReportLabResult.query.count() == 0


def test_laboratory_upload_route_unknown_text(
    auth_client,
    morning_report,
    report_patient,
    laboratory_indicators,
):
    url = report_patient_url(
        morning_report,
        report_patient,
    )

    response = auth_client.post(
        f"{url}/laboratory/",
        data={"source_text": "Произвольный текст"},
    )

    assert response.status_code == 302
    assert MorningReportLabResult.query.count() == 0


def test_laboratory_upload_route_updates_result(
    auth_client,
    morning_report,
    report_patient,
    laboratory_indicators,
):
    url = report_patient_url(
        morning_report,
        report_patient,
    )

    for time, value in [
        ("08:00", "120"),
        ("12:00", "135"),
    ]:
        response = auth_client.post(
            f"{url}/laboratory/",
            data={
                "source_text": (
                    "Дата завершения заказа: "
                    f"30.11.2026 {time}\n"
                    f"Гемоглобин - {value} г/л;"
                ),
            },
        )

        assert response.status_code == 302

    result = MorningReportLabResult.query.one()

    assert result.value == "135"
    assert result.result_datetime.hour == 12


def test_fluid_balance_save_route(
    auth_client,
    morning_report,
    report_patient,
):
    fluid = report_patient.fluid_balances[0]

    url = report_patient_url(
        morning_report,
        report_patient,
    )

    response = auth_client.post(
        f"{url}/fluid-balance/",
        data={
            f"fluid_{fluid.id}": "2500",
        },
    )

    assert response.status_code == 302

    db.session.refresh(fluid)

    assert fluid.value == 2500


def test_fluid_balance_save_route_zero(
    auth_client,
    morning_report,
    report_patient,
):
    fluid = report_patient.fluid_balances[0]

    url = report_patient_url(
        morning_report,
        report_patient,
    )

    response = auth_client.post(
        f"{url}/fluid-balance/",
        data={
            f"fluid_{fluid.id}": "0",
        },
    )

    assert response.status_code == 302

    db.session.refresh(fluid)

    assert fluid.value == 0


def test_fluid_balance_save_route_clears_value(
    auth_client,
    morning_report,
    report_patient,
):
    fluid = report_patient.fluid_balances[0]
    fluid.value = 1000

    db.session.commit()

    url = report_patient_url(
        morning_report,
        report_patient,
    )

    response = auth_client.post(
        f"{url}/fluid-balance/",
        data={
            f"fluid_{fluid.id}": "",
        },
    )

    assert response.status_code == 302

    db.session.refresh(fluid)

    assert fluid.value is None


@pytest.mark.parametrize(
    "value",
    ["-1", "abc", "1.5"],
)
def test_fluid_balance_save_route_invalid_value(
    auth_client,
    morning_report,
    report_patient,
    value,
):
    fluid = report_patient.fluid_balances[0]
    fluid.value = 1000

    db.session.commit()

    url = report_patient_url(
        morning_report,
        report_patient,
    )

    response = auth_client.post(
        f"{url}/fluid-balance/",
        data={
            f"fluid_{fluid.id}": value,
        },
    )

    assert response.status_code == 200

    db.session.refresh(fluid)

    assert fluid.value == 1000


def test_fluid_balance_save_route_is_atomic(
    auth_client,
    morning_report,
    report_patient,
):
    first, second = report_patient.fluid_balances[:2]

    first.value = 1000
    second.value = 500

    db.session.commit()

    url = report_patient_url(
        morning_report,
        report_patient,
    )

    response = auth_client.post(
        f"{url}/fluid-balance/",
        data={
            f"fluid_{first.id}": "2000",
            f"fluid_{second.id}": "-100",
        },
    )

    assert response.status_code == 200

    db.session.refresh(first)
    db.session.refresh(second)

    assert first.value == 1000
    assert second.value == 500


def test_fluid_indicator_add_route(
    auth_client,
    morning_report,
    report_patient,
):
    indicator = FluidBalanceIndicator.query.filter_by(name="Дренажи").one()

    url = report_patient_url(
        morning_report,
        report_patient,
    )

    response = auth_client.post(
        f"{url}/fluid-balance/add/",
        data={
            "indicator_id": str(indicator.id),
        },
    )

    assert response.status_code == 302

    fluid = FluidBalance.query.filter_by(
        report_patient_id=report_patient.id,
        indicator_id=indicator.id,
    ).one()

    assert fluid.name == "Дренажи"
    assert fluid.value is None


def test_fluid_indicator_add_preserves_entered_values(
    auth_client,
    morning_report,
    report_patient,
):
    fluid = report_patient.fluid_balances[0]

    indicator = FluidBalanceIndicator.query.filter_by(name="Дренажи").one()

    url = report_patient_url(
        morning_report,
        report_patient,
    )

    response = auth_client.post(
        f"{url}/fluid-balance/add/",
        data={
            "indicator_id": str(indicator.id),
            f"fluid_{fluid.id}": "2500",
        },
    )

    assert response.status_code == 302

    db.session.refresh(fluid)

    assert fluid.value == 2500

    assert (
        FluidBalance.query.filter_by(
            report_patient_id=report_patient.id,
            indicator_id=indicator.id,
        ).count()
        == 1
    )


def test_fluid_indicator_add_rejects_duplicate(
    auth_client,
    morning_report,
    report_patient,
):
    fluid = report_patient.fluid_balances[0]

    url = report_patient_url(
        morning_report,
        report_patient,
    )

    response = auth_client.post(
        f"{url}/fluid-balance/add/",
        data={
            "indicator_id": str(fluid.indicator_id),
        },
    )

    assert response.status_code == 400

    db.session.refresh(report_patient)

    assert len(report_patient.fluid_balances) == 3


def test_fluid_indicator_add_rejects_missing_indicator(
    auth_client,
    morning_report,
    report_patient,
):
    url = report_patient_url(
        morning_report,
        report_patient,
    )

    response = auth_client.post(
        f"{url}/fluid-balance/add/",
        data={"indicator_id": "999999"},
    )

    assert response.status_code == 400

    db.session.refresh(report_patient)

    assert len(report_patient.fluid_balances) == 3


def test_fluid_indicator_add_rolls_back_invalid_values(
    auth_client,
    morning_report,
    report_patient,
):
    fluid = report_patient.fluid_balances[0]
    fluid.value = 1000

    indicator = FluidBalanceIndicator.query.filter_by(name="Дренажи").one()

    db.session.commit()

    url = report_patient_url(
        morning_report,
        report_patient,
    )

    response = auth_client.post(
        f"{url}/fluid-balance/add/",
        data={
            "indicator_id": str(indicator.id),
            f"fluid_{fluid.id}": "-100",
        },
    )

    assert response.status_code == 200

    db.session.refresh(fluid)

    assert fluid.value == 1000

    assert (
        FluidBalance.query.filter_by(
            report_patient_id=report_patient.id,
            indicator_id=indicator.id,
        ).count()
        == 0
    )


@pytest.fixture
def extra_fluid(report_patient):
    indicator = FluidBalanceIndicator.query.filter_by(name="Дренажи").one()

    fluid = FluidBalance(
        report_patient_id=report_patient.id,
        indicator_id=indicator.id,
        name=indicator.name,
        position=4,
        value=100,
    )

    db.session.add(fluid)
    db.session.commit()

    return fluid


def test_fluid_indicator_delete_route(
    auth_client,
    morning_report,
    report_patient,
    extra_fluid,
):
    fluid_id = extra_fluid.id

    url = report_patient_url(
        morning_report,
        report_patient,
    )

    response = auth_client.post(f"{url}/fluid-balance/{fluid_id}/delete/")

    assert response.status_code == 302
    assert db.session.get(FluidBalance, fluid_id) is None


def test_fluid_indicator_delete_preserves_entered_values(
    auth_client,
    morning_report,
    report_patient,
    extra_fluid,
):
    standard_fluid = report_patient.fluid_balances[0]
    extra_id = extra_fluid.id

    url = report_patient_url(
        morning_report,
        report_patient,
    )

    response = auth_client.post(
        f"{url}/fluid-balance/{extra_id}/delete/",
        data={
            f"fluid_{standard_fluid.id}": "3000",
        },
    )

    assert response.status_code == 302

    db.session.refresh(standard_fluid)

    assert standard_fluid.value == 3000
    assert db.session.get(FluidBalance, extra_id) is None


def test_fluid_indicator_delete_rejects_standard(
    auth_client,
    morning_report,
    report_patient,
):
    fluid = report_patient.fluid_balances[0]
    fluid_id = fluid.id

    url = report_patient_url(
        morning_report,
        report_patient,
    )

    response = auth_client.post(f"{url}/fluid-balance/{fluid_id}/delete/")

    assert response.status_code == 200
    assert db.session.get(FluidBalance, fluid_id) is not None


def test_fluid_indicator_delete_rolls_back_changes(
    auth_client,
    morning_report,
    report_patient,
):
    first, second = report_patient.fluid_balances[:2]

    first.value = 1000
    db.session.commit()

    url = report_patient_url(
        morning_report,
        report_patient,
    )

    response = auth_client.post(
        f"{url}/fluid-balance/{second.id}/delete/",
        data={
            f"fluid_{first.id}": "5000",
        },
    )

    assert response.status_code == 200

    db.session.refresh(first)

    assert first.value == 1000
    assert db.session.get(FluidBalance, second.id) is not None


@pytest.fixture
def another_report(morning_report):
    return create_report(
        report_date=date(2026, 12, 1),
        initial_count=1,
        admitted=0,
        transferred=0,
        deceased=0,
    )


@pytest.mark.parametrize(
    ("method", "suffix"),
    [
        ("GET", "/edit/"),
        ("POST", "/edit/"),
        ("POST", "/delete/"),
        ("GET", "/laboratory/"),
        ("POST", "/laboratory/"),
        ("GET", "/fluid-balance/"),
        ("POST", "/fluid-balance/"),
        ("POST", "/fluid-balance/add/"),
    ],
)
def test_report_patient_route_rejects_wrong_report(
    auth_client,
    another_report,
    report_patient,
    method,
    suffix,
):
    url = report_patient_url(
        another_report,
        report_patient,
    )

    response = auth_client.open(
        f"{url}{suffix}",
        method=method,
    )

    assert response.status_code == 404


def test_fluid_delete_rejects_wrong_report_patient(
    auth_client,
    another_report,
    report_patient,
):
    another_patient = another_report.patients[0]

    fluid_id = report_patient.fluid_balances[0].id

    url = report_patient_url(
        another_report,
        another_patient,
    )

    response = auth_client.post(f"{url}/fluid-balance/{fluid_id}/delete/")

    assert response.status_code == 404

    assert (
        db.session.get(
            FluidBalance,
            fluid_id,
        )
        is not None
    )


@pytest.mark.parametrize(
    "path",
    [
        "/patients/999999/edit/",
        "/patients/999999/deactivate/",
        "/patients/999999/activate/",
        "/patients/999999/delete/",
        "/999999/edit/",
        "/999999/delete/",
        "/999999/patients/add/",
        "/999999/patients/create/",
        "/999999/patients/1/edit/",
        "/999999/patients/1/delete/",
        "/999999/patients/1/laboratory/",
        "/999999/patients/1/fluid-balance/",
        "/999999/patients/1/fluid-balance/add/",
        "/999999/patients/1/fluid-balance/1/delete/",
    ],
)
def test_post_missing_objects_returns_404(
    auth_client,
    path,
):
    response = auth_client.post(f"{BASE_URL}{path}")

    assert response.status_code == 404


def test_report_export_route(
    auth_client,
    morning_report,
):
    response = auth_client.get(f"{BASE_URL}/{morning_report.id}/export/")

    assert response.status_code == 200

    assert response.mimetype == (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )

    assert "attachment" in response.headers["Content-Disposition"]

    assert ".docx" in response.headers["Content-Disposition"]

    document = Document(BytesIO(response.data))

    assert len(document.tables) == 1

    assert "30.11.2026" in document.paragraphs[0].text
