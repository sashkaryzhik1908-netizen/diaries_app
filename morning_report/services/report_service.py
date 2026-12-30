from app import db
from morning_report.models import (
    FluidBalance,
    FluidBalanceIndicator,
    MorningReport,
    MorningReportPatient,
    Patient,
)
from morning_report.services.laboratory_service import (
    copy_previous_lab_results,
)


def get_reports(page=None, per_page=10):
    query = MorningReport.query.order_by(
        MorningReport.report_date.desc()
    )

    if page is not None:
        return query.paginate(
            page=page,
            per_page=per_page,
            error_out=False,
        )

    return query.all()


def get_report(report_id):
    return db.session.get(MorningReport, report_id)


def get_report_by_date(report_date):
    return MorningReport.query.filter_by(
        report_date=report_date,
    ).first()


def create_report(
    report_date,
    initial_count,
    admitted,
    transferred,
    deceased,
    deceased_patients="",
):
    report = MorningReport(
        report_date=report_date,
        initial_count=initial_count,
        admitted=admitted,
        transferred=transferred,
        deceased=deceased,
        deceased_patients=deceased_patients,
    )

    active_patients = (
        Patient.query.filter_by(is_active=True)
        .filter(Patient.admission_date <= report_date)
        .order_by(Patient.full_name)
        .all()
    )

    for patient in active_patients:
        add_patient_to_report(report, patient)

    db.session.add(report)
    db.session.commit()

    return report


def update_report(
    report,
    report_date,
    initial_count,
    admitted,
    transferred,
    deceased,
    deceased_patients="",
):
    report.report_date = report_date
    report.initial_count = initial_count
    report.admitted = admitted
    report.transferred = transferred
    report.deceased = deceased
    report.deceased_patients = deceased_patients

    db.session.commit()

    return report


def delete_report(report):
    db.session.delete(report)
    db.session.commit()


def add_patient_to_report(report, patient):
    """Добавляет пациента в сводку."""

    if any(item.patient_id == patient.id for item in report.patients):
        raise ValueError("Пациент уже добавлен в сводку.")

    position = (
        max(
            (item.position for item in report.patients),
            default=0,
        )
        + 1
    )

    report_patient = MorningReportPatient(
        patient=patient,
        patient_id=patient.id,
        full_name=patient.full_name,
        birth_date=patient.birth_date,
        diagnosis=patient.diagnosis,
        admission_date=patient.admission_date,
        position=position,
    )

    default_indicators = (
        FluidBalanceIndicator.query.filter_by(is_default=True)
        .order_by(FluidBalanceIndicator.position)
        .all()
    )

    for indicator in default_indicators:
        report_patient.fluid_balances.append(
            FluidBalance(
                indicator_id=indicator.id,
                name=indicator.name,
                position=indicator.position,
            )
        )

    copy_previous_lab_results(
        report_patient=report_patient,
        patient_id=patient.id,
        report_date=report.report_date,
    )

    report.patients.append(report_patient)

    return report_patient


def get_available_patients(report):
    """Возвращает пациентов, доступных для добавления."""

    existing_ids = [
        patient.patient_id
        for patient in report.patients
        if patient.patient_id is not None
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


def get_report_patient(report, report_patient_id):
    return MorningReportPatient.query.filter_by(
        id=report_patient_id,
        report_id=report.id,
    ).first()


def update_report_patient(
    report_patient,
    full_name,
    birth_date,
    diagnosis,
    admission_date,
):
    report_patient.full_name = full_name.strip()
    report_patient.birth_date = birth_date
    report_patient.diagnosis = diagnosis.strip()
    report_patient.admission_date = admission_date

    db.session.commit()

    return report_patient


def remove_report_patient(report_patient):
    db.session.delete(report_patient)
    db.session.commit()
