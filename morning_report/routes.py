from flask import (
    abort,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)
from flask_login import login_required
from flask_wtf import FlaskForm
from sqlalchemy.exc import IntegrityError

from app.extensions import db

from . import bp
from .forms import (
    FluidBalanceForm,
    FluidIndicatorAddForm,
    LaboratoryUploadForm,
    MorningReportForm,
    PatientForm,
    ReportPatientForm,
)
from .models import Patient
from .services.export_service import export_morning_report
from .services.fluid_balance_service import (
    add_fluid_indicator,
    get_available_fluid_indicators,
    get_fluid_balance,
    remove_fluid_indicator,
    save_fluid_balances,
)
from .services.laboratory_service import (
    get_display_value,
    save_lab_results,
)
from .services.patient_service import (
    activate_patient,
    create_patient,
    deactivate_patient,
    delete_patient,
    get_patient,
    get_patients,
    update_patient,
)
from .services.presentation_service import (
    build_patient_table,
    get_patient_age,
)
from .services.report_service import (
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

# Вспомогательные функции


def _get_fluid_context(report_id, report_patient_id):
    """Возвращает сводку и пациента или вызывает ошибку 404."""

    report = get_report(report_id)

    if report is None:
        abort(404)

    report_patient = get_report_patient(
        report,
        report_patient_id,
    )

    if report_patient is None:
        abort(404)

    return report, report_patient


def _render_fluid_balance(report, report_patient):
    """Формирует страницу редактирования гидробаланса."""

    form = FluidBalanceForm()
    add_form = FluidIndicatorAddForm()

    available_indicators = get_available_fluid_indicators(
        report_patient,
    )

    add_form.indicator_id.choices = [
        (indicator.id, indicator.name) for indicator in available_indicators
    ]

    return render_template(
        "morning_report/fluid_balance_form.html",
        report=report,
        patient=report_patient,
        form=form,
        add_form=add_form,
        action_form=FlaskForm(),
        available_indicators=available_indicators,
    )


# Главная страница модуля


@bp.route("/")
@login_required
def index():
    pagination = get_reports(
        page=request.args.get("page", 1, type=int),
        per_page=10,
    )

    return render_template(
        "morning_report/index.html",
        reports=pagination.items,
        pagination=pagination,
        action_form=FlaskForm(),
    )


# Управление пациентами


@bp.route("/patients/")
@login_required
def patients():
    return render_template(
        "morning_report/patients.html",
        patients=get_patients(),
        action_form=FlaskForm(),
    )


@bp.route("/patients/archive/")
@login_required
def patients_archive():
    search = request.args.get("q", "").strip()

    pagination = get_patients(
        active_only=False,
        archived_only=True,
        page=request.args.get("page", 1, type=int),
        per_page=20,
        search=search,
    )

    return render_template(
        "morning_report/patients.html",
        patients=pagination.items,
        pagination=pagination,
        search_query=search,
        action_form=FlaskForm(),
        archive=True,
    )


@bp.route("/patients/create/", methods=["GET", "POST"])
@login_required
def patient_create():
    form = PatientForm()

    if form.validate_on_submit():
        create_patient(
            full_name=form.full_name.data,
            birth_date=form.birth_date.data,
            diagnosis=form.diagnosis.data,
            admission_date=form.admission_date.data,
        )

        flash("Пациент успешно добавлен.", "success")

        return redirect(url_for("morning_report.patients"))

    return render_template(
        "morning_report/patient_form.html",
        form=form,
        title="Добавление пациента",
    )


@bp.route("/patients/<int:patient_id>/edit/", methods=["GET", "POST"])
@login_required
def patient_edit(patient_id):
    patient = get_patient(patient_id)

    if patient is None:
        abort(404)

    form = PatientForm(obj=patient)

    if form.validate_on_submit():
        update_patient(
            patient=patient,
            full_name=form.full_name.data,
            birth_date=form.birth_date.data,
            diagnosis=form.diagnosis.data,
            admission_date=form.admission_date.data,
        )

        flash("Данные пациента обновлены.", "success")

        return redirect(url_for("morning_report.patients"))

    return render_template(
        "morning_report/patient_form.html",
        form=form,
        title="Редактирование пациента",
    )


@bp.route("/patients/<int:patient_id>/deactivate/", methods=["POST"])
@login_required
def patient_deactivate(patient_id):
    if not FlaskForm().validate_on_submit():
        abort(400)

    patient = get_patient(patient_id)

    if patient is None:
        abort(404)

    deactivate_patient(patient)

    flash("Пациент перемещён в архив.", "success")

    return redirect(url_for("morning_report.patients"))


@bp.route("/patients/<int:patient_id>/activate/", methods=["POST"])
@login_required
def patient_activate(patient_id):
    if not FlaskForm().validate_on_submit():
        abort(400)

    patient = get_patient(patient_id)

    if patient is None:
        abort(404)

    activate_patient(patient)

    flash("Пациент восстановлен.", "success")

    return redirect(url_for("morning_report.patients_archive"))


@bp.route("/patients/<int:patient_id>/delete/", methods=["POST"])
@login_required
def patient_delete(patient_id):
    if not FlaskForm().validate_on_submit():
        abort(400)

    patient = get_patient(patient_id)

    if patient is None:
        abort(404)

    try:
        delete_patient(patient)

    except ValueError as error:
        db.session.rollback()
        flash(str(error), "danger")

    except IntegrityError:
        db.session.rollback()
        flash(
            "Невозможно удалить пациента: существуют связанные записи.",
            "danger",
        )

    else:
        flash("Пациент удалён из архива.", "success")

    return redirect(url_for("morning_report.patients_archive"))


# Управление утренними сводками


@bp.route("/create/", methods=["GET", "POST"])
@login_required
def report_create():
    form = MorningReportForm()

    if form.validate_on_submit():
        try:
            report = create_report(
                report_date=form.report_date.data,
                initial_count=form.initial_count.data,
                admitted=form.admitted.data,
                transferred=form.transferred.data,
                deceased=form.deceased.data,
                deceased_patients=form.deceased_patients.data,
            )

        except IntegrityError:
            db.session.rollback()

            if get_report_by_date(form.report_date.data) is None:
                raise

            form.report_date.errors.append("Сводка на указанную дату уже существует.")

        else:
            flash("Утренняя сводка создана.", "success")

            return redirect(
                url_for(
                    "morning_report.report_detail",
                    report_id=report.id,
                )
            )

    return render_template(
        "morning_report/report_form.html",
        form=form,
        title="Создание утренней сводки",
    )


@bp.route("/<int:report_id>/")
@login_required
def report_detail(report_id):
    report = get_report(report_id)

    if report is None:
        abort(404)

    return render_template(
        "morning_report/report_detail.html",
        report=report,
        action_form=FlaskForm(),
        get_display_value=get_display_value,
        build_patient_table=build_patient_table,
        get_patient_age=get_patient_age,
    )


@bp.route("/<int:report_id>/edit/", methods=["GET", "POST"])
@login_required
def report_edit(report_id):
    report = get_report(report_id)

    if report is None:
        abort(404)

    form = MorningReportForm(
        obj=report,
        report=report,
    )

    if form.validate_on_submit():
        try:
            update_report(
                report=report,
                report_date=form.report_date.data,
                initial_count=form.initial_count.data,
                admitted=form.admitted.data,
                transferred=form.transferred.data,
                deceased=form.deceased.data,
                deceased_patients=form.deceased_patients.data,
            )

        except IntegrityError:
            db.session.rollback()

            existing = get_report_by_date(
                form.report_date.data,
            )

            if existing is None or existing.id == report_id:
                raise

            form.report_date.errors.append("Сводка на указанную дату уже существует.")

        else:
            flash("Утренняя сводка обновлена.", "success")

            return redirect(
                url_for(
                    "morning_report.report_detail",
                    report_id=report.id,
                )
            )

    return render_template(
        "morning_report/report_form.html",
        form=form,
        report=report,
        title="Редактирование утренней сводки",
    )


@bp.route("/<int:report_id>/delete/", methods=["POST"])
@login_required
def report_delete(report_id):
    if not FlaskForm().validate_on_submit():
        abort(400)

    report = get_report(report_id)

    if report is None:
        abort(404)

    delete_report(report)

    flash("Утренняя сводка удалена.", "success")

    return redirect(url_for("morning_report.index"))


# Управление пациентами внутри сводки


@bp.route(
    "/<int:report_id>/patients/add/",
    methods=["GET", "POST"],
)
@login_required
def report_patient_add(report_id):
    report = get_report(report_id)

    if report is None:
        abort(404)

    form = ReportPatientForm()

    available_patients = get_available_patients(report)

    form.patient_id.choices = [
        (patient.id, patient.full_name) for patient in available_patients
    ]

    if form.validate_on_submit():
        patient = get_patient(form.patient_id.data)

        if patient is None:
            abort(404)

        try:
            report_patient = add_patient_to_report(
                report,
                patient,
            )

            db.session.commit()

        except (ValueError, IntegrityError):
            db.session.rollback()
            flash(
                "Не удалось добавить пациента в сводку.",
                "danger",
            )

        else:
            flash("Пациент добавлен в сводку.", "success")

            return redirect(
                url_for(
                    "morning_report.report_detail",
                    report_id=report.id,
                    _anchor=f"patient-{report_patient.id}",
                )
            )

    return render_template(
        "morning_report/report_patient_add.html",
        report=report,
        form=form,
        available_patients=available_patients,
    )


@bp.route(
    "/<int:report_id>/patients/create/",
    methods=["GET", "POST"],
)
@login_required
def report_patient_create(report_id):
    report = get_report(report_id)

    if report is None:
        abort(404)

    form = PatientForm()

    if form.validate_on_submit():
        if form.admission_date.data > report.report_date:
            form.admission_date.errors.append(
                "Дата поступления не может быть позже даты сводки."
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

                report_patient = add_patient_to_report(
                    report,
                    patient,
                )

                db.session.commit()

            except (ValueError, IntegrityError):
                db.session.rollback()
                flash(
                    "Не удалось создать пациента и добавить его в сводку.",
                    "danger",
                )

            else:
                flash(
                    "Новый пациент добавлен в сводку.",
                    "success",
                )

                return redirect(
                    url_for(
                        "morning_report.report_detail",
                        report_id=report.id,
                        _anchor=f"patient-{report_patient.id}",
                    )
                )

    return render_template(
        "morning_report/patient_form.html",
        form=form,
        title="Добавление пациента в сводку",
        report=report,
    )


@bp.route(
    "/<int:report_id>/patients/<int:report_patient_id>/edit/",
    methods=["GET", "POST"],
)
@login_required
def report_patient_edit(report_id, report_patient_id):
    report = get_report(report_id)

    if report is None:
        abort(404)

    report_patient = get_report_patient(
        report,
        report_patient_id,
    )

    if report_patient is None:
        abort(404)

    form = PatientForm(obj=report_patient)

    if form.validate_on_submit():
        if form.admission_date.data > report.report_date:
            form.admission_date.errors.append(
                "Дата поступления не может быть позже даты сводки."
            )

        else:
            update_report_patient(
                report_patient=report_patient,
                full_name=form.full_name.data,
                birth_date=form.birth_date.data,
                diagnosis=form.diagnosis.data,
                admission_date=form.admission_date.data,
            )

            flash("Данные пациента обновлены.", "success")

            return redirect(
                url_for(
                    "morning_report.report_detail",
                    report_id=report.id,
                    _anchor=f"patient-{report_patient.id}",
                )
            )

    return render_template(
        "morning_report/patient_form.html",
        form=form,
        title="Редактирование пациента в сводке",
        report=report,
        patient=report_patient,
    )


@bp.route(
    "/<int:report_id>/patients/<int:report_patient_id>/delete/",
    methods=["POST"],
)
@login_required
def report_patient_delete(report_id, report_patient_id):
    if not FlaskForm().validate_on_submit():
        abort(400)

    report = get_report(report_id)

    if report is None:
        abort(404)

    report_patient = get_report_patient(
        report,
        report_patient_id,
    )

    if report_patient is None:
        abort(404)

    remove_report_patient(report_patient)

    flash("Пациент исключён из сводки.", "success")

    return redirect(
        url_for(
            "morning_report.report_detail",
            report_id=report.id,
        )
    )


# Лабораторные показатели


@bp.route(
    "/<int:report_id>/patients/<int:report_patient_id>/laboratory/",
    methods=["GET", "POST"],
)
@login_required
def report_patient_laboratory(report_id, report_patient_id):
    report = get_report(report_id)

    if report is None:
        abort(404)

    report_patient = get_report_patient(
        report,
        report_patient_id,
    )

    if report_patient is None:
        abort(404)

    form = LaboratoryUploadForm()

    if form.validate_on_submit():
        try:
            result = save_lab_results(
                report_patient=report_patient,
                source_text=form.source_text.data,
            )

        except IntegrityError:
            db.session.rollback()

            flash(
                "Не удалось сохранить лабораторные показатели.",
                "danger",
            )

        else:
            if result["added"] or result["updated"]:
                flash(
                    f"Добавлено: {result['added']}. "
                    f"Обновлено: {result['updated']}. "
                    f"Пропущено: {result['skipped']}.",
                    "success",
                )

            elif result["skipped"]:
                flash(
                    "Новых лабораторных результатов нет.",
                    "info",
                )

            else:
                flash(
                    "Подходящие лабораторные показатели не найдены.",
                    "warning",
                )

            return redirect(
                url_for(
                    "morning_report.report_detail",
                    report_id=report.id,
                    _anchor=f"patient-{report_patient.id}",
                )
            )

    return render_template(
        "morning_report/laboratory_form.html",
        form=form,
        report=report,
        patient=report_patient,
        get_display_value=get_display_value,
    )


# Гидробаланс


@bp.route(
    "/<int:report_id>/patients/<int:report_patient_id>/fluid-balance/",
    methods=["GET", "POST"],
)
@login_required
def report_patient_fluid_balance(report_id, report_patient_id):
    report, report_patient = _get_fluid_context(
        report_id,
        report_patient_id,
    )

    form = FluidBalanceForm()

    if form.validate_on_submit():
        try:
            save_fluid_balances(
                report_patient,
                request.form,
            )

            db.session.commit()

        except ValueError as error:
            db.session.rollback()
            flash(str(error), "danger")

        except IntegrityError:
            db.session.rollback()
            flash(
                "Не удалось сохранить гидробаланс.",
                "danger",
            )

        else:
            flash("Гидробаланс сохранён.", "success")

            return redirect(
                url_for(
                    "morning_report.report_detail",
                    report_id=report.id,
                    _anchor=f"patient-{report_patient.id}",
                )
            )

    return _render_fluid_balance(
        report,
        report_patient,
    )


@bp.route(
    "/<int:report_id>/patients/<int:report_patient_id>/fluid-balance/add/",
    methods=["POST"],
)
@login_required
def report_patient_fluid_add(report_id, report_patient_id):
    report, report_patient = _get_fluid_context(
        report_id,
        report_patient_id,
    )

    form = FluidIndicatorAddForm()

    form.indicator_id.choices = [
        (indicator.id, indicator.name)
        for indicator in get_available_fluid_indicators(
            report_patient,
        )
    ]

    if not form.validate_on_submit():
        flash(
            "Выберите доступный показатель.",
            "warning",
        )

        return _render_fluid_balance(
            report,
            report_patient,
        ), 400

    try:
        save_fluid_balances(
            report_patient,
            request.form,
        )

        add_fluid_indicator(
            report_patient,
            form.indicator_id.data,
        )

        db.session.commit()

    except ValueError as error:
        db.session.rollback()
        flash(str(error), "danger")

    except IntegrityError:
        db.session.rollback()
        flash(
            "Не удалось добавить показатель.",
            "danger",
        )

    else:
        flash("Показатель добавлен.", "success")

        return redirect(
            url_for(
                "morning_report.report_patient_fluid_balance",
                report_id=report.id,
                report_patient_id=report_patient.id,
            )
        )

    return _render_fluid_balance(
        report,
        report_patient,
    )


@bp.route(
    "/<int:report_id>/patients/<int:report_patient_id>/"
    "fluid-balance/<int:fluid_balance_id>/delete/",
    methods=["POST"],
)
@login_required
def report_patient_fluid_delete(
    report_id,
    report_patient_id,
    fluid_balance_id,
):
    if not FlaskForm().validate_on_submit():
        abort(400)

    report, report_patient = _get_fluid_context(
        report_id,
        report_patient_id,
    )

    fluid_balance = get_fluid_balance(
        report_patient,
        fluid_balance_id,
    )

    if fluid_balance is None:
        abort(404)

    try:
        save_fluid_balances(
            report_patient,
            request.form,
        )

        remove_fluid_indicator(fluid_balance)

        db.session.commit()

    except ValueError as error:
        db.session.rollback()
        flash(str(error), "danger")

    except IntegrityError:
        db.session.rollback()
        flash(
            "Не удалось удалить показатель.",
            "danger",
        )

    else:
        flash("Показатель удалён.", "success")

        return redirect(
            url_for(
                "morning_report.report_patient_fluid_balance",
                report_id=report.id,
                report_patient_id=report_patient.id,
            )
        )

    return _render_fluid_balance(
        report,
        report_patient,
    )


# Экспорт утренней сводки


@bp.route("/<int:report_id>/export/")
@login_required
def report_export(report_id):
    report = get_report(report_id)

    if report is None:
        abort(404)

    document = export_morning_report(report)

    filename = f"Утренняя сводка {report.report_date:%d.%m.%Y}.docx"

    return send_file(
        document,
        as_attachment=True,
        download_name=filename,
        mimetype=(
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        ),
        max_age=0,
    )
