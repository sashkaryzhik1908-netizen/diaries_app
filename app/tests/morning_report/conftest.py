from datetime import date

import pytest
from werkzeug.security import generate_password_hash

from app.extensions import db
from app.models import User
from laboratory.models import (
    LaboratoryAlias,
    LaboratoryCategory,
    LaboratoryIndicator,
)
from morning_report.models import Patient
from morning_report.seed import seed_fluid_balance_indicators
from morning_report.services.report_service import create_report


@pytest.fixture
def app_context(app):
    """Предоставляет контекст приложения."""
    with app.app_context():
        yield


@pytest.fixture
def user(app_context):
    """Создаёт обычного пользователя."""
    user = User(
        username="morning_user",
        password=generate_password_hash("123456"),
        is_admin=False,
        is_superuser=False,
    )

    db.session.add(user)
    db.session.commit()

    return user


@pytest.fixture
def second_user(app_context):
    """Создаёт второго обычного пользователя."""
    user = User(
        username="second_morning_user",
        password=generate_password_hash("123456"),
        is_admin=False,
        is_superuser=False,
    )

    db.session.add(user)
    db.session.commit()

    return user


@pytest.fixture
def auth_client(client, user):
    """Предоставляет авторизованного клиента."""
    client.post(
        "/login",
        data={
            "username": user.username,
            "password": "123456",
        },
    )

    with client.session_transaction() as session:
        assert session.get("_user_id") == str(user.id)

    return client


@pytest.fixture
def patient(app_context):
    """Создаёт тестового пациента."""
    patient = Patient(
        full_name="Тестовый Пациент",
        birth_date=date(1980, 5, 15),
        diagnosis="Тестовый диагноз",
        admission_date=date(2026, 11, 28),
        is_active=True,
    )

    db.session.add(patient)
    db.session.commit()

    return patient


@pytest.fixture
def fluid_indicators(app_context):
    """Заполняет справочник показателей гидробаланса."""
    seed_fluid_balance_indicators()


@pytest.fixture
def morning_report(patient, fluid_indicators):
    """Создаёт утреннюю сводку с пациентом."""
    return create_report(
        report_date=date(2026, 11, 30),
        initial_count=1,
        admitted=0,
        transferred=0,
        deceased=0,
    )


@pytest.fixture
def report_patient(morning_report):
    """Возвращает пациента в составе сводки."""
    return morning_report.patients[0]


@pytest.fixture
def laboratory_indicators(app_context):
    """Создаёт справочник лабораторных показателей."""

    cbc = LaboratoryCategory(
        name="ОАК",
        slug="cbc",
    )

    biochemistry = LaboratoryCategory(
        name="Биохимия",
        slug="biochemistry",
    )

    db.session.add_all([cbc, biochemistry])
    db.session.flush()

    indicators = {
        "HGB": LaboratoryIndicator(
            category_id=cbc.id,
            name="Гемоглобин",
            code="HGB",
            unit="г/л",
            precision=0,
        ),
        "WBC": LaboratoryIndicator(
            category_id=cbc.id,
            name="Лейкоциты",
            code="WBC",
            unit="10^9/л",
            precision=1,
        ),
        "CREA": LaboratoryIndicator(
            category_id=biochemistry.id,
            name="Креатинин",
            code="CREA",
            unit="мкмоль/л",
            precision=0,
        ),
        "TP": LaboratoryIndicator(
            category_id=biochemistry.id,
            name="Общий белок",
            code="TP",
            unit="г/л",
            precision=1,
        ),
    }

    indicators["HGB"].aliases.append(LaboratoryAlias(alias="HGB"))

    db.session.add_all(indicators.values())
    db.session.commit()

    return indicators
