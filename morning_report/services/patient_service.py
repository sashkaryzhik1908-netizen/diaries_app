from app import db
from morning_report.models import MorningReportPatient, Patient


def get_patients(
    active_only=True,
    archived_only=False,
    page=None,
    per_page=20,
    search=None,
):
    query = Patient.query

    if active_only:
        query = query.filter_by(is_active=True)

    if archived_only:
        query = query.filter_by(is_active=False)

    if search:
        query = query.filter(Patient.full_name.ilike(f"%{search.upper().strip()}%"))

    query = query.order_by(Patient.full_name)

    if page is not None:
        return query.paginate(
            page=page,
            per_page=per_page,
            error_out=False,
        )

    return query.all()


def get_patient(patient_id):
    return db.session.get(Patient, patient_id)


def create_patient(full_name, birth_date, diagnosis, admission_date):
    patient = Patient(
        full_name=full_name.strip(),
        birth_date=birth_date,
        diagnosis=diagnosis.strip(),
        admission_date=admission_date,
    )

    db.session.add(patient)
    db.session.commit()

    return patient


def update_patient(
    patient,
    full_name,
    birth_date,
    diagnosis,
    admission_date,
):
    patient.full_name = full_name.strip()
    patient.birth_date = birth_date
    patient.diagnosis = diagnosis.strip()
    patient.admission_date = admission_date

    db.session.commit()

    return patient


def deactivate_patient(patient):
    patient.is_active = False
    db.session.commit()


def activate_patient(patient):
    patient.is_active = True
    db.session.commit()


def is_patient_used(patient):
    return (
        MorningReportPatient.query.filter_by(
            patient_id=patient.id,
        ).first()
        is not None
    )


def delete_patient(patient):
    if patient.is_active:
        raise ValueError("Удалить можно только архивного пациента.")

    report_patients = MorningReportPatient.query.filter_by(
        patient_id=patient.id,
    ).all()

    for report_patient in report_patients:
        report_patient.patient = None

    db.session.delete(patient)
    db.session.commit()
