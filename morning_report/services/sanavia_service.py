
from app import db
from morning_report.models import (
    Patient,
    SanaviaOutcome,
    SanaviaReport,
    SanaviaReportPatient,
)


def get_available_sanavia_patients(report):
    """Возвращает пациентов, доступных для добавления в отчёт Санавиа."""

    existing_ids = [
        item.patient_id
        for item in report.patients
        if item.patient_id is not None
    ]

    return (
        Patient.query.filter(
            Patient.is_active.is_(True),
            Patient.id.notin_(existing_ids),
            Patient.admission_date <= report.report_date,
        )
        .order_by(Patient.full_name)
        .all()
    )



def add_patient_to_sanavia_report(report, patient):
    """Добавляет пациента в отчёт с переносом данных из предыдущих отчётов."""

    if any(
        item.patient_id == patient.id
        for item in report.patients
    ):
        raise ValueError("Пациент уже добавлен в отчёт.")

    position = max(
        (item.position for item in report.patients),
        default=-1,
    ) + 1

    # Ищем последнюю запись этого пациента в более ранних отчётах.
    previous_report_patient = (
        SanaviaReportPatient.query
        .join(SanaviaReport)
        .filter(
            SanaviaReportPatient.patient_id == patient.id,
            SanaviaReport.report_date < report.report_date,
        )
        .order_by(
            SanaviaReport.report_date.desc(),
            SanaviaReport.id.desc(),
        )
        .first()
    )

    if previous_report_patient is not None:
        # Переносим данные из предыдущего отчёта.
        report_patient = SanaviaReportPatient(
            patient=patient,
            full_name=previous_report_patient.full_name,
            birth_date=previous_report_patient.birth_date,
            diagnosis=previous_report_patient.diagnosis,
            hospital_admission_date=(
                previous_report_patient.hospital_admission_date
            ),
            icu_admission_date=(
                previous_report_patient.icu_admission_date
            ),
            icu_admission_time=(
                previous_report_patient.icu_admission_time
            ),
            outcome_id=previous_report_patient.outcome_id,
            result=previous_report_patient.result,
            treatments=list(previous_report_patient.treatments),
            position=position,
        )

    else:
        # Для пациента без предыдущих отчётов используем исход по умолчанию.
        default_outcome = SanaviaOutcome.query.filter_by(
            name="Остается в ОРИТ",
        ).first()

        if default_outcome is None:
            raise ValueError(
                "Не найден исход «Остается в ОРИТ»."
            )

        report_patient = SanaviaReportPatient(
            patient=patient,
            full_name=patient.full_name,
            birth_date=patient.birth_date,
            diagnosis=patient.diagnosis,
            icu_admission_date=patient.admission_date,
            outcome=default_outcome,
            position=position,
        )

    report.patients.append(report_patient)

    return report_patient



def get_sanavia_report_patient(report, report_patient_id):
    """Получает пациента конкретного отчёта Санавиа."""

    return SanaviaReportPatient.query.filter_by(
        id=report_patient_id,
        report_id=report.id,
    ).first()


def remove_sanavia_report_patient(report_patient):
    """Исключает пациента только из отчёта Санавиа."""

    db.session.delete(report_patient)
    db.session.commit()
