from app.extensions import db
from morning_report.models import (
    FluidBalance,
    FluidBalanceIndicator,
)


def get_available_fluid_indicators(report_patient):
    """Возвращает доступные показатели гидробаланса."""

    existing_ids = [item.indicator_id for item in report_patient.fluid_balances]

    return (
        FluidBalanceIndicator.query.filter(
            FluidBalanceIndicator.id.notin_(existing_ids)
        )
        .order_by(FluidBalanceIndicator.position)
        .all()
    )


def add_fluid_indicator(report_patient, indicator_id):
    """Добавляет показатель гидробаланса пациента."""

    indicator = db.session.get(
        FluidBalanceIndicator,
        indicator_id,
    )

    if indicator is None:
        raise ValueError("Показатель не найден.")

    if any(item.indicator_id == indicator_id for item in report_patient.fluid_balances):
        raise ValueError("Показатель уже добавлен.")

    position = (
        max(
            (item.position for item in report_patient.fluid_balances),
            default=0,
        )
        + 1
    )

    fluid_balance = FluidBalance(
        indicator_id=indicator.id,
        name=indicator.name,
        position=position,
    )

    report_patient.fluid_balances.append(fluid_balance)

    return fluid_balance


def get_fluid_balance(report_patient, fluid_balance_id):
    """Возвращает показатель гидробаланса пациента."""

    return FluidBalance.query.filter_by(
        id=fluid_balance_id,
        report_patient_id=report_patient.id,
    ).first()


def remove_fluid_indicator(fluid_balance):
    """Удаляет дополнительный показатель гидробаланса."""

    if fluid_balance.indicator.is_default:
        raise ValueError("Стандартный показатель нельзя удалить.")

    db.session.delete(fluid_balance)


def save_fluid_balances(report_patient, values):
    """Сохраняет значения гидробаланса пациента."""

    validated_values = []

    for item in report_patient.fluid_balances:
        field_name = f"fluid_{item.id}"

        if field_name not in values:
            continue

        raw_value = values[field_name].strip()

        if not raw_value:
            validated_values.append((item, None))
            continue

        try:
            value = int(raw_value)
        except ValueError:
            raise ValueError(f"{item.name}: введите целое число.")

        if value < 0:
            raise ValueError(f"{item.name}: значение не может быть отрицательным.")

        validated_values.append((item, value))

    for item, value in validated_values:
        item.value = value
