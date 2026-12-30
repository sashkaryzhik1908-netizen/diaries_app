from datetime import date

from flask_wtf import FlaskForm
from wtforms import (
    DateField,
    IntegerField,
    SelectField,
    SelectMultipleField,
    StringField,
    SubmitField,
    TextAreaField,
    TimeField,
)
from wtforms.validators import (
    DataRequired,
    InputRequired,
    Length,
    NumberRange,
    Optional,
    ValidationError,
)

from .models import (
    MorningReport,
    SanaviaOutcome,
    SanaviaReport,
    SanaviaTreatment,
)


class PatientForm(FlaskForm):
    full_name = StringField(
        "ФИО пациента",
        validators=[
            DataRequired(),
            Length(max=255),
        ],
        filters=[lambda value: value.strip() if value else value],
    )

    birth_date = DateField(
        "Дата рождения",
        validators=[DataRequired()],
        format="%Y-%m-%d",
    )

    diagnosis = TextAreaField(
        "Диагноз",
        validators=[DataRequired()],
        filters=[lambda value: value.strip() if value else value],
    )

    admission_date = DateField(
        "Дата поступления в ОРИТ",
        validators=[DataRequired()],
        format="%Y-%m-%d",
    )

    submit = SubmitField("Сохранить")

    def validate_admission_date(self, field):
        if field.data and field.data > date.today():
            raise ValidationError("Дата поступления не может быть в будущем.")

        if self.birth_date.data and field.data and field.data < self.birth_date.data:
            raise ValidationError(
                "Дата поступления не может быть раньше даты рождения."
            )

    def validate_birth_date(self, field):
        if field.data and field.data > date.today():
            raise ValidationError("Дата рождения не может быть в будущем.")


class MorningReportForm(FlaskForm):
    report_date = DateField(
        "Дата сводки",
        validators=[DataRequired()],
        format="%Y-%m-%d",
    )

    initial_count = IntegerField(
        "Состояло",
        validators=[InputRequired(), NumberRange(min=0)],
        default=0,
    )

    admitted = IntegerField(
        "Поступило",
        validators=[InputRequired(), NumberRange(min=0)],
        default=0,
    )

    transferred = IntegerField(
        "Переведено",
        validators=[InputRequired(), NumberRange(min=0)],
        default=0,
    )

    deceased = IntegerField(
        "Умерло",
        validators=[InputRequired(), NumberRange(min=0)],
        default=0,
    )
    deceased_patients = TextAreaField(
        "Сведения об умерших пациентах",
        filters=[lambda value: value.strip() if value else ""],
    )

    submit = SubmitField("Сохранить")

    def __init__(self, *args, report=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.report = report

    def validate_report_date(self, field):
        if field.data > date.today():
            raise ValidationError("Дата сводки не может быть в будущем.")

        query = MorningReport.query.filter_by(
            report_date=field.data,
        )

        if self.report is not None:
            query = query.filter(MorningReport.id != self.report.id)

        if query.first() is not None:
            raise ValidationError("Сводка на указанную дату уже существует.")

        if self.report is not None:
            for patient in self.report.patients:
                if patient.admission_date > field.data:
                    raise ValidationError(
                        "Дата сводки не может быть раньше даты "
                        f"поступления пациента: "
                        f"{patient.full_name}."
                    )

                if any(
                    result.result_datetime.date() > field.data
                    for result in patient.lab_results
                ):
                    raise ValidationError(
                        "Дата сводки не может быть раньше даты "
                        f"лабораторных исследований пациента: {patient.full_name}."
                    )

    def validate(self, extra_validators=None):
        if not super().validate(extra_validators=extra_validators):
            return False

        current_count = (
            self.initial_count.data
            + self.admitted.data
            - self.transferred.data
            - self.deceased.data
        )

        if current_count < 0:
            self.deceased.errors.append(
                "Количество оставшихся пациентов не может быть отрицательным."
            )
            return False

        return True


class ReportPatientForm(FlaskForm):
    patient_id = SelectField(
        "Пациент",
        coerce=int,
        validators=[InputRequired()],
    )

    submit = SubmitField("Добавить")


class LaboratoryUploadForm(FlaskForm):
    source_text = TextAreaField(
        "Текст лабораторных исследований",
        validators=[DataRequired()],
        filters=[lambda value: value.strip() if value else value],
    )

    submit = SubmitField("Загрузить анализы")


class FluidBalanceForm(FlaskForm):
    submit = SubmitField("Сохранить")


class FluidIndicatorAddForm(FlaskForm):
    indicator_id = SelectField(
        "Показатель",
        coerce=int,
        validators=[InputRequired()],
    )

    submit = SubmitField("Добавить")


class SanaviaReportForm(FlaskForm):
    report_date = DateField(
        "Дата отчёта",
        validators=[DataRequired()],
        format="%Y-%m-%d",
    )

    submit = SubmitField("Создать отчёт")

    def validate_report_date(self, field):
        if field.data > date.today():
            raise ValidationError("Дата отчёта не может быть в будущем.")

        if SanaviaReport.query.filter_by(
            report_date=field.data,
        ).first() is not None:
            raise ValidationError(
                "Отчёт «Санавиа» на указанную дату уже существует."
            )


class SanaviaPatientForm(FlaskForm):
    full_name = StringField(
        "Ф.И.О. пациента",
        validators=[
            DataRequired(),
            Length(max=255),
        ],
        filters=[lambda value: value.strip() if value else value],
    )

    birth_date = DateField(
        "Дата рождения",
        validators=[DataRequired()],
        format="%Y-%m-%d",
    )

    hospital_admission_date = DateField(
        "Дата госпитализации",
        validators=[Optional()],
        format="%Y-%m-%d",
    )

    icu_admission_date = DateField(
        "Дата поступления в ОРИТ",
        validators=[DataRequired()],
        format="%Y-%m-%d",
    )

    icu_admission_time = TimeField(
        "Время поступления в ОРИТ",
        validators=[Optional()],
        format="%H:%M",
    )

    diagnosis = TextAreaField(
        "Диагноз",
        validators=[DataRequired()],
        filters=[lambda value: value.strip() if value else value],
    )

    outcome_id = SelectField(
        "Исход заболевания",
        coerce=int,
        validators=[InputRequired()],
    )

    treatment_ids = SelectMultipleField(
        "Проводимое лечение",
        coerce=int,
    )

    result = TextAreaField(
        "Результат",
        filters=[lambda value: value.strip() if value else ""],
    )

    submit = SubmitField("Сохранить")

    def validate_birth_date(self, field):
        if field.data and field.data > date.today():
            raise ValidationError("Дата рождения не может быть в будущем.")

    def validate_icu_admission_date(self, field):
        if field.data and field.data > date.today():
            raise ValidationError(
                "Дата поступления в ОРИТ не может быть в будущем."
            )

        if self.birth_date.data and field.data:
            if field.data < self.birth_date.data:
                raise ValidationError(
                    "Дата поступления в ОРИТ не может быть раньше даты рождения."
                )

    def validate_hospital_admission_date(self, field):
        if field.data and field.data > date.today():
            raise ValidationError(
                "Дата госпитализации не может быть в будущем."
            )

        if self.icu_admission_date.data and field.data:
            if field.data > self.icu_admission_date.data:
                raise ValidationError(
                    "Дата госпитализации не может быть позже даты поступления в ОРИТ."
                )
