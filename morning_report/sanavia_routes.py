from sqlalchemy.exc import IntegrityError

from flask import abort, flash, redirect, render_template, request, send_file, url_for
from flask_login import login_required
from flask_wtf import FlaskForm

from app.extensions import db

from . import bp
from .forms import (
    PatientForm,
    ReportPatientForm,
    SanaviaPatientForm,
    SanaviaReportForm,
)
from .models import (
    Patient,
    SanaviaOutcome,
    SanaviaReport,
    SanaviaReportPatient,
    SanaviaTreatment,
)
from .services.patient_service import get_patients
from .services.sanavia_service import (
    add_patient_to_sanavia_report,
    get_available_sanavia_patients,
    get_sanavia_report_patient,
    remove_sanavia_report_patient,
)
from .services.sanavia_export_service import (
    export_sanavia_report,
)


@bp.route("/sanavia/")
@login_required
def sanavia_index():
    page = request.args.get("page", 1, type=int)

    reports = (
        SanaviaReport.query
        .order_by(SanaviaReport.report_date.desc())
        .paginate(
            page=page,
            per_page=10,
            error_out=False,
        )
    )

    return render_template(
        "morning_report/sanavia/index.html",
        reports=reports,
        pagination=reports,
        action_form=FlaskForm(),
        nav_page="sanavia",
        nav_label="Санавиа",
    )



@bp.route("/sanavia/<int:report_id>/")
@login_required
def sanavia_detail(report_id):
    report = db.session.get(SanaviaReport, report_id)

    if report is None:
        abort(404)

    return render_template(
        "morning_report/sanavia/detail.html",
        report=report,
        action_form=FlaskForm(),
        nav_page="sanavia",
        nav_label="Просмотр отчёта",
    )


@bp.route(
    "/sanavia/<int:report_id>/patients/<int:report_patient_id>/edit/",
    methods=["GET", "POST"],
)
@login_required
def sanavia_patient_edit(report_id, report_patient_id):
    report = db.session.get(SanaviaReport, report_id)

    if report is None:
        abort(404)

    report_patient = SanaviaReportPatient.query.filter_by(
        id=report_patient_id,
        report_id=report_id,
    ).first()

    if report_patient is None:
        abort(404)

    form = SanaviaPatientForm(obj=report_patient)

    # Заполняем варианты выбора из справочников.
    form.outcome_id.choices = [
        (outcome.id, outcome.name)
        for outcome in SanaviaOutcome.query.order_by(
            SanaviaOutcome.name,
        ).all()
    ]

    form.treatment_ids.choices = [
        (treatment.id, treatment.name)
        for treatment in SanaviaTreatment.query.order_by(
            SanaviaTreatment.name,
        ).all()
    ]

    # При первом открытии формы выбираем сохранённые виды лечения.
    if not form.is_submitted():
        form.treatment_ids.data = [
            treatment.id
            for treatment in report_patient.treatments
        ]

    if form.validate_on_submit():
        report_patient.full_name = form.full_name.data
        report_patient.birth_date = form.birth_date.data
        report_patient.hospital_admission_date = (
            form.hospital_admission_date.data
        )
        report_patient.icu_admission_date = form.icu_admission_date.data
        report_patient.icu_admission_time = form.icu_admission_time.data
        report_patient.diagnosis = form.diagnosis.data
        report_patient.outcome_id = form.outcome_id.data

        treatment_ids = form.treatment_ids.data or []

        report_patient.treatments = (
            SanaviaTreatment.query.filter(
                SanaviaTreatment.id.in_(treatment_ids),
            ).all()
            if treatment_ids else []
        )
        report_patient.result = form.result.data or ""

        db.session.commit()

        flash("Данные пациента сохранены.", "success")

        return redirect(
            url_for(
                "morning_report.sanavia_detail",
                report_id=report.id,
            )
        )

    return render_template(
        "morning_report/sanavia/patient_form.html",
        form=form,
        report=report,
        report_patient=report_patient,
        title="Редактирование пациента",
        nav_page="sanavia",
        nav_label="Редактирование пациента",
    )



@bp.route("/sanavia/create/", methods=["GET", "POST"])
@login_required
def sanavia_create():
    form = SanaviaReportForm()

    if form.validate_on_submit():
        report = SanaviaReport(
            report_date=form.report_date.data,
        )

        db.session.add(report)
        db.session.flush()

        patients = get_patients(active_only=True)

        try:
            for patient in patients:
                add_patient_to_sanavia_report(report, patient)

            db.session.commit()

        except (ValueError, IntegrityError):
            db.session.rollback()
            flash(
                "Не удалось создать отчёт «Санавиа».",
                "danger",
            )
            return redirect(
                url_for("morning_report.sanavia_index")
            )

        flash(
            "Отчёт «Санавиа» успешно создан. "
            f"Добавлено пациентов: {len(patients)}.",
            "success",
        )

        return redirect(
            url_for("morning_report.sanavia_index")
        )

    return render_template(
        "morning_report/sanavia/report_form.html",
        form=form,
        title="Создание отчёта «Санавиа»",
        nav_page="sanavia",
        nav_label="Создание отчёта",
    )


@bp.route("/sanavia/<int:report_id>/delete/", methods=["POST"])
@login_required
def sanavia_delete(report_id):
    if not FlaskForm().validate_on_submit():
        abort(400)

    report = db.session.get(SanaviaReport, report_id)

    if report is None:
        abort(404)

    db.session.delete(report)
    db.session.commit()

    flash("Отчёт «Санавиа» удалён.", "success")

    return redirect(url_for("morning_report.sanavia_index"))


@bp.route(
    "/sanavia/<int:report_id>/patients/add/",
    methods=["GET", "POST"],
)
@login_required
def sanavia_patient_add(report_id):
    report = db.session.get(SanaviaReport, report_id)

    if report is None:
        abort(404)

    form = ReportPatientForm()

    available_patients = get_available_sanavia_patients(report)

    form.patient_id.choices = [
        (patient.id, patient.full_name)
        for patient in available_patients
    ]

    if form.validate_on_submit():
        patient = db.session.get(Patient, form.patient_id.data)

        if patient is None:
            abort(404)

        try:
            report_patient = add_patient_to_sanavia_report(
                report,
                patient,
            )
            db.session.commit()

        except (ValueError, IntegrityError):
            db.session.rollback()
            flash(
                "Не удалось добавить пациента в отчёт.",
                "danger",
            )

        else:
            flash("Пациент добавлен в отчёт.", "success")
            return redirect(
                url_for(
                    "morning_report.sanavia_detail",
                    report_id=report.id,
                )
            )

    return render_template(
        "morning_report/sanavia/patient_add.html",
        report=report,
        form=form,
        available_patients=available_patients,
    )


@bp.route(
    "/sanavia/<int:report_id>/patients/create/",
    methods=["GET", "POST"],
)
@login_required
def sanavia_patient_create(report_id):
    report = db.session.get(SanaviaReport, report_id)

    if report is None:
        abort(404)

    form = PatientForm()

    if form.validate_on_submit():
        if form.admission_date.data > report.report_date:
            form.admission_date.errors.append(
                "Дата поступления не может быть позже даты отчёта."
            )
        else:
            try:
                patient = Patient(
                    full_name=form.full_name.data,
                    birth_date=form.birth_date.data,
                    diagnosis=form.diagnosis.data,
                    admission_date=form.admission_date.data,
                )

                db.session.add(patient)
                db.session.flush()

                report_patient = add_patient_to_sanavia_report(
                    report,
                    patient,
                )

                db.session.commit()

            except (ValueError, IntegrityError):
                db.session.rollback()
                flash(
                    "Не удалось создать пациента и добавить его в отчёт.",
                    "danger",
                )

            else:
                flash(
                    "Новый пациент добавлен в отчёт.",
                    "success",
                )
                return redirect(
                    url_for(
                        "morning_report.sanavia_detail",
                        report_id=report.id,
                    )
                )

    return render_template(
        "morning_report/sanavia/patient_create.html",
        form=form,
        report=report,
        title="Добавление пациента в отчёт Санавиа",
        nav_page="sanavia",
        nav_label="Добавление пациента",
    )


@bp.route(
    "/sanavia/<int:report_id>/patients/<int:report_patient_id>/delete/",
    methods=["POST"],
)
@login_required
def sanavia_patient_delete(report_id, report_patient_id):
    if not FlaskForm().validate_on_submit():
        abort(400)

    report = db.session.get(SanaviaReport, report_id)

    if report is None:
        abort(404)

    report_patient = get_sanavia_report_patient(
        report,
        report_patient_id,
    )

    if report_patient is None:
        abort(404)

    remove_sanavia_report_patient(report_patient)

    flash("Пациент исключён из отчёта Санавиа.", "success")

    return redirect(
        url_for(
            "morning_report.sanavia_detail",
            report_id=report.id,
        )
    )


@bp.route("/sanavia/<int:report_id>/export/")
@login_required
def sanavia_export(report_id):
    """Экспортирует отчёт «Санавиа» в Word."""

    report = db.session.get(SanaviaReport, report_id)

    if report is None:
        abort(404)

    output = export_sanavia_report(report)

    filename = f"{report.report_date:%d.%m.%Y}.docx"

    return send_file(
        output,
        as_attachment=True,
        download_name=filename,
        mimetype=(
            "application/vnd.openxmlformats-officedocument."
            "wordprocessingml.document"
        ),
    )
