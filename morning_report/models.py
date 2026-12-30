from datetime import date, time

from app import db


class Patient(db.Model):
    __tablename__ = "patients"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(255), nullable=False)
    birth_date = db.Column(db.Date, nullable=False)
    diagnosis = db.Column(db.Text, nullable=False)
    admission_date = db.Column(db.Date, nullable=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True)

    def get_age(self, on_date=None):
        on_date = on_date or date.today()

        return (
            on_date.year
            - self.birth_date.year
            - (
                (on_date.month, on_date.day)
                < (self.birth_date.month, self.birth_date.day)
            )
        )

    def __repr__(self):
        return self.full_name


class MorningReport(db.Model):
    __tablename__ = "morning_reports"

    id = db.Column(db.Integer, primary_key=True)
    report_date = db.Column(db.Date, nullable=False, unique=True)

    initial_count = db.Column(db.Integer, nullable=False, default=0)
    admitted = db.Column(db.Integer, nullable=False, default=0)
    transferred = db.Column(db.Integer, nullable=False, default=0)
    deceased = db.Column(db.Integer, nullable=False, default=0)
    deceased_patients = db.Column(
        db.Text,
        nullable=False,
        default="",
        server_default="",
    )
    patients = db.relationship(
        "MorningReportPatient",
        back_populates="report",
        cascade="all, delete-orphan",
        order_by="MorningReportPatient.position",
    )

    @property
    def current_count(self):
        return self.initial_count + self.admitted - self.transferred - self.deceased

    def __repr__(self):
        return f"Утренняя сводка от {self.report_date:%d.%m.%Y}"


class MorningReportPatient(db.Model):
    __tablename__ = "morning_report_patients"

    id = db.Column(db.Integer, primary_key=True)

    report_id = db.Column(
        db.Integer,
        db.ForeignKey("morning_reports.id"),
        nullable=False,
    )

    patient_id = db.Column(
        db.Integer,
        db.ForeignKey("patients.id", ondelete="SET NULL"),
        nullable=True,
    )

    full_name = db.Column(db.String(255), nullable=False)
    birth_date = db.Column(db.Date, nullable=False)
    diagnosis = db.Column(db.Text, nullable=False)
    admission_date = db.Column(db.Date, nullable=False)

    position = db.Column(db.Integer, nullable=False, default=0)

    lab_results = db.relationship(
        "MorningReportLabResult",
        back_populates="report_patient",
        cascade="all, delete-orphan",
    )

    report = db.relationship(
        "MorningReport",
        back_populates="patients",
    )

    fluid_balances = db.relationship(
        "FluidBalance",
        back_populates="report_patient",
        cascade="all, delete-orphan",
        order_by="FluidBalance.position",
    )

    patient = db.relationship("Patient")

    __table_args__ = (
        db.UniqueConstraint(
            "report_id",
            "patient_id",
            name="uq_report_patient",
        ),
    )

    def __repr__(self):
        return self.full_name


class MorningReportLabResult(db.Model):
    __tablename__ = "morning_report_lab_results"

    id = db.Column(db.Integer, primary_key=True)

    report_patient_id = db.Column(
        db.Integer,
        db.ForeignKey("morning_report_patients.id"),
        nullable=False,
    )

    indicator_id = db.Column(
        db.Integer,
        db.ForeignKey("laboratory_indicator.id"),
        nullable=False,
    )

    value = db.Column(db.String(50), nullable=False)
    result_datetime = db.Column(db.DateTime, nullable=False)

    report_patient = db.relationship(
        "MorningReportPatient",
        back_populates="lab_results",
    )

    indicator = db.relationship("LaboratoryIndicator")

    __table_args__ = (
        db.UniqueConstraint(
            "report_patient_id",
            "indicator_id",
            name="uq_report_patient_indicator",
        ),
    )


class FluidBalanceIndicator(db.Model):
    __tablename__ = "fluid_balance_indicators"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    is_default = db.Column(db.Boolean, nullable=False, default=False)
    position = db.Column(db.Integer, nullable=False, default=0)

    def __repr__(self):
        return self.name


class FluidBalance(db.Model):
    __tablename__ = "fluid_balances"

    id = db.Column(db.Integer, primary_key=True)

    report_patient_id = db.Column(
        db.Integer,
        db.ForeignKey("morning_report_patients.id"),
        nullable=False,
    )

    indicator_id = db.Column(
        db.Integer,
        db.ForeignKey("fluid_balance_indicators.id"),
        nullable=False,
    )

    name = db.Column(db.String(100), nullable=False)
    value = db.Column(db.Integer, nullable=True)
    position = db.Column(db.Integer, nullable=False, default=0)

    report_patient = db.relationship(
        "MorningReportPatient",
        back_populates="fluid_balances",
    )

    indicator = db.relationship("FluidBalanceIndicator")

    __table_args__ = (
        db.UniqueConstraint(
            "report_patient_id",
            "indicator_id",
            name="uq_report_patient_fluid_indicator",
        ),
    )


# ---------------------------------------------------------
# Отчёт «Санавиа»
# ---------------------------------------------------------


class SanaviaReport(db.Model):
    __tablename__ = "sanavia_reports"

    id = db.Column(db.Integer, primary_key=True)
    report_date = db.Column(db.Date, nullable=False, unique=True)

    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=db.func.now(),
    )

    patients = db.relationship(
        "SanaviaReportPatient",
        back_populates="report",
        cascade="all, delete-orphan",
        order_by="SanaviaReportPatient.position",
    )

    def __repr__(self):
        return f"Отчёт «Санавиа» от {self.report_date:%d.%m.%Y}"


class SanaviaOutcome(db.Model):
    """Справочник исходов пребывания пациента."""

    __tablename__ = "sanavia_outcomes"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    position = db.Column(db.Integer, nullable=False, default=0)

    patients = db.relationship(
        "SanaviaReportPatient",
        back_populates="outcome",
    )

    def __repr__(self):
        return self.name


class SanaviaTreatment(db.Model):
    """Справочник видов проводимого лечения."""

    __tablename__ = "sanavia_treatments"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False, unique=True)
    position = db.Column(db.Integer, nullable=False, default=0)

    def __repr__(self):
        return self.name


sanavia_report_patient_treatments = db.Table(
    "sanavia_report_patient_treatments",
    db.Column(
        "report_patient_id",
        db.Integer,
        db.ForeignKey("sanavia_report_patients.id"),
        primary_key=True,
    ),
    db.Column(
        "treatment_id",
        db.Integer,
        db.ForeignKey("sanavia_treatments.id"),
        primary_key=True,
    ),
)


class SanaviaReportPatient(db.Model):
    """Данные пациента в конкретном отчёте «Санавиа»."""

    __tablename__ = "sanavia_report_patients"

    id = db.Column(db.Integer, primary_key=True)

    report_id = db.Column(
        db.Integer,
        db.ForeignKey("sanavia_reports.id"),
        nullable=False,
    )

    patient_id = db.Column(
        db.Integer,
        db.ForeignKey("patients.id", ondelete="SET NULL"),
        nullable=True,
    )

    # Снимок данных пациента на момент формирования отчёта.
    full_name = db.Column(db.String(255), nullable=False)
    birth_date = db.Column(db.Date, nullable=False)
    diagnosis = db.Column(db.Text, nullable=False)

    # Дата поступления в стационар.
    hospital_admission_date = db.Column(db.Date, nullable=True)

    # Дата поступления в ОРИТ.
    icu_admission_date = db.Column(db.Date, nullable=False)
    # Время поступления в ОРИТ.
    icu_admission_time = db.Column(db.Time, nullable=True)

    outcome_id = db.Column(
        db.Integer,
        db.ForeignKey("sanavia_outcomes.id"),
        nullable=False,
    )

    # Дополнительный текст для графы «Результат».
    result = db.Column(db.Text, nullable=False, default="")

    position = db.Column(db.Integer, nullable=False, default=0)

    report = db.relationship(
        "SanaviaReport",
        back_populates="patients",
    )

    patient = db.relationship("Patient")

    outcome = db.relationship(
        "SanaviaOutcome",
        back_populates="patients",
    )

    treatments = db.relationship(
        "SanaviaTreatment",
        secondary=sanavia_report_patient_treatments,
    )

    __table_args__ = (
        db.UniqueConstraint(
            "report_id",
            "patient_id",
            name="uq_sanavia_report_patient",
        ),
    )

    def __repr__(self):
        return self.full_name
