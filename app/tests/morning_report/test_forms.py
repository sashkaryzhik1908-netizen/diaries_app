from datetime import date, timedelta

import pytest
from werkzeug.datastructures import MultiDict

from morning_report.forms import (
    FluidBalanceForm,
    FluidIndicatorAddForm,
    LaboratoryUploadForm,
    MorningReportForm,
    PatientForm,
    ReportPatientForm,
)
from morning_report.services.laboratory_service import (
    save_lab_results,
)


def get_patient_form_data(**kwargs):
    """Возвращает корректные данные формы пациента."""

    data = {
        "full_name": "Тестовый Пациент",
        "birth_date": "1980-05-15",
        "diagnosis": "Тестовый диагноз",
        "admission_date": "2026-11-28",
    }

    data.update(kwargs)

    return MultiDict(data)


def get_report_form_data(**kwargs):
    """Возвращает корректные данные формы сводки."""

    data = {
        "report_date": "2026-11-30",
        "initial_count": "8",
        "admitted": "3",
        "transferred": "2",
        "deceased": "0",
        "deceased_patients": "",
    }

    data.update(kwargs)

    return MultiDict(data)


def test_valid_patient_form(app_context):
    form = PatientForm(formdata=get_patient_form_data())

    assert form.validate()
    assert form.full_name.data == "Тестовый Пациент"
    assert form.birth_date.data == date(1980, 5, 15)
    assert form.admission_date.data == date(2026, 11, 28)


@pytest.mark.parametrize(
    "field_name",
    [
        "full_name",
        "birth_date",
        "diagnosis",
        "admission_date",
    ],
)
def test_patient_form_required_fields(
    app_context,
    field_name,
):
    form = PatientForm(formdata=get_patient_form_data(**{field_name: ""}))

    assert not form.validate()
    assert field_name in form.errors


@pytest.mark.parametrize(
    "field_name",
    ["full_name", "diagnosis"],
)
def test_patient_form_rejects_whitespace(
    app_context,
    field_name,
):
    form = PatientForm(formdata=get_patient_form_data(**{field_name: "   "}))

    assert not form.validate()
    assert field_name in form.errors


def test_patient_form_strips_text(app_context):
    form = PatientForm(
        formdata=get_patient_form_data(
            full_name="  Тестовый Пациент  ",
            diagnosis="  Тестовый диагноз  ",
        )
    )

    assert form.validate()
    assert form.full_name.data == "Тестовый Пациент"
    assert form.diagnosis.data == "Тестовый диагноз"


def test_patient_form_max_name_length(app_context):
    form = PatientForm(
        formdata=get_patient_form_data(
            full_name="А" * 255,
        )
    )

    assert form.validate()


def test_patient_form_rejects_long_name(app_context):
    form = PatientForm(
        formdata=get_patient_form_data(
            full_name="А" * 256,
        )
    )

    assert not form.validate()
    assert "full_name" in form.errors


def test_patient_form_rejects_future_birth_date(
    app_context,
):
    tomorrow = date.today() + timedelta(days=1)

    form = PatientForm(
        formdata=get_patient_form_data(
            birth_date=tomorrow.isoformat(),
        )
    )

    assert not form.validate()

    assert "Дата рождения не может быть в будущем." in form.birth_date.errors


def test_patient_form_rejects_future_admission_date(
    app_context,
):
    tomorrow = date.today() + timedelta(days=1)

    form = PatientForm(
        formdata=get_patient_form_data(
            admission_date=tomorrow.isoformat(),
        )
    )

    assert not form.validate()

    assert "Дата поступления не может быть в будущем." in form.admission_date.errors


def test_patient_form_rejects_admission_before_birth(
    app_context,
):
    form = PatientForm(
        formdata=get_patient_form_data(
            birth_date="1980-05-15",
            admission_date="1980-05-14",
        )
    )

    assert not form.validate()

    assert (
        "Дата поступления не может быть раньше даты рождения."
        in form.admission_date.errors
    )


def test_patient_form_allows_admission_on_birth_date(
    app_context,
):
    form = PatientForm(
        formdata=get_patient_form_data(
            birth_date="2026-11-28",
            admission_date="2026-11-28",
        )
    )

    assert form.validate()


@pytest.mark.parametrize(
    "field_name",
    ["birth_date", "admission_date"],
)
def test_patient_form_rejects_invalid_date(
    app_context,
    field_name,
):
    form = PatientForm(formdata=get_patient_form_data(**{field_name: "invalid"}))

    assert not form.validate()
    assert field_name in form.errors


def test_valid_morning_report_form(app_context):
    form = MorningReportForm(formdata=get_report_form_data())

    assert form.validate()
    assert form.report_date.data == date(2026, 11, 30)
    assert form.initial_count.data == 8
    assert form.admitted.data == 3
    assert form.transferred.data == 2
    assert form.deceased.data == 0


def test_morning_report_form_allows_zero_values(
    app_context,
):
    form = MorningReportForm(
        formdata=get_report_form_data(
            initial_count="0",
            admitted="0",
            transferred="0",
            deceased="0",
        )
    )

    assert form.validate()


@pytest.mark.parametrize(
    "field_name",
    [
        "report_date",
        "initial_count",
        "admitted",
        "transferred",
        "deceased",
    ],
)
def test_morning_report_form_required_fields(
    app_context,
    field_name,
):
    form = MorningReportForm(formdata=get_report_form_data(**{field_name: ""}))

    assert not form.validate()
    assert field_name in form.errors


@pytest.mark.parametrize(
    "field_name",
    [
        "initial_count",
        "admitted",
        "transferred",
        "deceased",
    ],
)
def test_morning_report_form_rejects_negative_values(
    app_context,
    field_name,
):
    form = MorningReportForm(formdata=get_report_form_data(**{field_name: "-1"}))

    assert not form.validate()
    assert field_name in form.errors


@pytest.mark.parametrize(
    "value",
    ["abc", "1.5", "1,5"],
)
def test_morning_report_form_rejects_invalid_integer(
    app_context,
    value,
):
    form = MorningReportForm(
        formdata=get_report_form_data(
            initial_count=value,
        )
    )

    assert not form.validate()
    assert "initial_count" in form.errors


def test_morning_report_form_rejects_negative_current_count(
    app_context,
):
    form = MorningReportForm(
        formdata=get_report_form_data(
            initial_count="1",
            admitted="0",
            transferred="2",
            deceased="0",
        )
    )

    assert not form.validate()

    assert (
        "Количество оставшихся пациентов не может быть отрицательным."
        in form.deceased.errors
    )


def test_morning_report_form_allows_zero_current_count(
    app_context,
):
    form = MorningReportForm(
        formdata=get_report_form_data(
            initial_count="2",
            admitted="0",
            transferred="1",
            deceased="1",
        )
    )

    assert form.validate()


def test_morning_report_form_rejects_future_date(
    app_context,
):
    tomorrow = date.today() + timedelta(days=1)

    form = MorningReportForm(
        formdata=get_report_form_data(
            report_date=tomorrow.isoformat(),
        )
    )

    assert not form.validate()

    assert "Дата сводки не может быть в будущем." in form.report_date.errors


def test_morning_report_form_rejects_invalid_date(
    app_context,
):
    form = MorningReportForm(
        formdata=get_report_form_data(
            report_date="invalid",
        )
    )

    assert not form.validate()
    assert "report_date" in form.errors


def test_morning_report_form_rejects_duplicate_date(
    morning_report,
):
    form = MorningReportForm(
        formdata=get_report_form_data(
            report_date=morning_report.report_date.isoformat(),
        )
    )

    assert not form.validate()

    assert "Сводка на указанную дату уже существует." in form.report_date.errors


def test_morning_report_form_allows_same_date_on_edit(
    morning_report,
):
    form = MorningReportForm(
        formdata=get_report_form_data(
            report_date=morning_report.report_date.isoformat(),
        ),
        report=morning_report,
    )

    assert form.validate()


def test_morning_report_form_allows_date_change(
    morning_report,
):
    form = MorningReportForm(
        formdata=get_report_form_data(
            report_date="2026-12-01",
        ),
        report=morning_report,
    )

    assert form.validate()


def test_morning_report_form_rejects_date_before_admission(
    morning_report,
    report_patient,
):
    form = MorningReportForm(
        formdata=get_report_form_data(
            report_date="2026-11-27",
        ),
        report=morning_report,
    )

    assert not form.validate()

    assert (
        "Дата сводки не может быть раньше даты "
        f"поступления пациента: {report_patient.full_name}." in form.report_date.errors
    )


def test_morning_report_form_rejects_date_before_lab_results(
    morning_report,
    report_patient,
    laboratory_indicators,
):
    save_lab_results(
        report_patient,
        ("Дата завершения заказа: 30.11.2026 08:00\nГемоглобин - 120 г/л;"),
    )

    form = MorningReportForm(
        formdata=get_report_form_data(
            report_date="2026-11-29",
        ),
        report=morning_report,
    )

    assert not form.validate()

    assert (
        "Дата сводки не может быть раньше даты "
        "лабораторных исследований пациента: "
        f"{report_patient.full_name}." in form.report_date.errors
    )


def test_morning_report_form_allows_empty_deceased_patients(
    app_context,
):
    form = MorningReportForm(
        formdata=get_report_form_data(
            deceased_patients="",
        )
    )

    assert form.validate()
    assert form.deceased_patients.data == ""


def test_morning_report_form_strips_deceased_patients(
    app_context,
):
    form = MorningReportForm(
        formdata=get_report_form_data(
            deceased_patients="  Тестовая запись  ",
        )
    )

    assert form.validate()

    assert form.deceased_patients.data == "Тестовая запись"


def test_morning_report_form_deceased_details_are_optional(
    app_context,
):
    form = MorningReportForm(
        formdata=get_report_form_data(
            deceased="1",
            deceased_patients="",
        )
    )

    assert form.validate()


def test_morning_report_form_allows_details_without_deceased_count(
    app_context,
):
    form = MorningReportForm(
        formdata=get_report_form_data(
            deceased="0",
            deceased_patients="Тестовая запись",
        )
    )

    assert form.validate()


def test_valid_report_patient_form(patient):
    form = ReportPatientForm(formdata=MultiDict({"patient_id": str(patient.id)}))

    form.patient_id.choices = [(patient.id, patient.full_name)]

    assert form.validate()
    assert form.patient_id.data == patient.id


@pytest.mark.parametrize(
    "value",
    ["", "abc", "999999"],
)
def test_invalid_report_patient_form(patient, value):
    form = ReportPatientForm(formdata=MultiDict({"patient_id": value}))

    form.patient_id.choices = [(patient.id, patient.full_name)]

    assert not form.validate()
    assert "patient_id" in form.errors


def test_valid_laboratory_upload_form(app_context):
    source_text = "Дата завершения заказа: 30.11.2026 08:00\nГемоглобин - 120 г/л;"

    form = LaboratoryUploadForm(formdata=MultiDict({"source_text": source_text}))

    assert form.validate()
    assert form.source_text.data == source_text


@pytest.mark.parametrize(
    "value",
    ["", "   ", "\n\n"],
)
def test_laboratory_upload_form_rejects_empty_text(
    app_context,
    value,
):
    form = LaboratoryUploadForm(formdata=MultiDict({"source_text": value}))

    assert not form.validate()
    assert "source_text" in form.errors


def test_laboratory_upload_form_strips_text(app_context):
    form = LaboratoryUploadForm(
        formdata=MultiDict({"source_text": "  Тестовый текст  "})
    )

    assert form.validate()
    assert form.source_text.data == "Тестовый текст"


def test_valid_fluid_balance_form(app_context):
    form = FluidBalanceForm(formdata=MultiDict())

    assert form.validate()


def test_valid_fluid_indicator_add_form(app_context):
    form = FluidIndicatorAddForm(formdata=MultiDict({"indicator_id": "1"}))

    form.indicator_id.choices = [
        (1, "Дренажи"),
        (2, "Рвота"),
    ]

    assert form.validate()
    assert form.indicator_id.data == 1


@pytest.mark.parametrize(
    "value",
    ["", "abc", "999999"],
)
def test_invalid_fluid_indicator_add_form(
    app_context,
    value,
):
    form = FluidIndicatorAddForm(formdata=MultiDict({"indicator_id": value}))

    form.indicator_id.choices = [
        (1, "Дренажи"),
        (2, "Рвота"),
    ]

    assert not form.validate()
    assert "indicator_id" in form.errors
