from datetime import date

import pytest
from sqlalchemy import select

from app.extensions import db
from morning_report.models import (
    FluidBalance,
    FluidBalanceIndicator,
)
from morning_report.services.fluid_balance_service import (
    add_fluid_indicator,
    get_available_fluid_indicators,
    get_fluid_balance,
    remove_fluid_indicator,
    save_fluid_balances,
)
from morning_report.services.patient_service import (
    deactivate_patient,
    delete_patient,
)
from morning_report.services.report_service import create_report


def get_indicator_by_name(name):
    """Возвращает показатель гидробаланса по названию."""
    return db.session.scalar(
        select(FluidBalanceIndicator).where(FluidBalanceIndicator.name == name)
    )


def test_default_fluid_indicators(report_patient):
    names = [item.name for item in report_patient.fluid_balances]

    assert names == [
        "ВВЕДЕНО",
        "ДИУРЕЗ",
        "ВЫДЕЛЕНО",
    ]


def test_default_fluid_values_are_empty(report_patient):
    assert all(item.value is None for item in report_patient.fluid_balances)


def test_get_available_fluid_indicators(report_patient):
    indicators = get_available_fluid_indicators(report_patient)

    names = {indicator.name for indicator in indicators}

    assert "Дренажи" in names
    assert "ВВЕДЕНО" not in names
    assert "ДИУРЕЗ" not in names
    assert "ВЫДЕЛЕНО" not in names


def test_add_fluid_indicator(report_patient):
    indicator = get_indicator_by_name("Дренажи")

    fluid_balance = add_fluid_indicator(
        report_patient,
        indicator.id,
    )

    db.session.commit()

    assert fluid_balance.id is not None
    assert fluid_balance.name == "Дренажи"
    assert fluid_balance.value is None
    assert len(report_patient.fluid_balances) == 4


def test_add_fluid_indicator_position(report_patient):
    indicator = get_indicator_by_name("Дренажи")

    max_position = max(item.position for item in report_patient.fluid_balances)

    fluid_balance = add_fluid_indicator(
        report_patient,
        indicator.id,
    )

    assert fluid_balance.position == max_position + 1


def test_cannot_add_duplicate_fluid_indicator(report_patient):
    indicator = get_indicator_by_name("ВВЕДЕНО")

    with pytest.raises(ValueError):
        add_fluid_indicator(
            report_patient,
            indicator.id,
        )

    assert len(report_patient.fluid_balances) == 3


def test_cannot_add_nonexistent_fluid_indicator(report_patient):
    with pytest.raises(ValueError):
        add_fluid_indicator(
            report_patient,
            999999,
        )


def test_remove_additional_fluid_indicator(report_patient):
    indicator = get_indicator_by_name("Дренажи")

    fluid_balance = add_fluid_indicator(
        report_patient,
        indicator.id,
    )

    db.session.commit()

    fluid_balance_id = fluid_balance.id

    remove_fluid_indicator(fluid_balance)
    db.session.commit()

    assert (
        db.session.get(
            FluidBalance,
            fluid_balance_id,
        )
        is None
    )

    assert len(report_patient.fluid_balances) == 3


@pytest.mark.parametrize(
    "name",
    ["ВВЕДЕНО", "ДИУРЕЗ", "ВЫДЕЛЕНО"],
)
def test_cannot_remove_default_fluid_indicator(
    report_patient,
    name,
):
    fluid_balance = next(
        item for item in report_patient.fluid_balances if item.name == name
    )

    with pytest.raises(ValueError):
        remove_fluid_indicator(fluid_balance)

    assert len(report_patient.fluid_balances) == 3


def test_removed_indicator_becomes_available(report_patient):
    indicator = get_indicator_by_name("Дренажи")

    fluid_balance = add_fluid_indicator(
        report_patient,
        indicator.id,
    )

    db.session.commit()

    remove_fluid_indicator(fluid_balance)
    db.session.commit()

    assert indicator in get_available_fluid_indicators(report_patient)


def test_save_fluid_balances(report_patient):
    values = {
        "ВВЕДЕНО": 2500,
        "ДИУРЕЗ": 1800,
        "ВЫДЕЛЕНО": 2100,
    }

    form_data = {
        f"fluid_{item.id}": str(values[item.name])
        for item in report_patient.fluid_balances
    }

    save_fluid_balances(
        report_patient,
        form_data,
    )

    db.session.commit()

    for item in report_patient.fluid_balances:
        assert item.value == values[item.name]


def test_update_fluid_balance(report_patient):
    item = report_patient.fluid_balances[0]

    save_fluid_balances(
        report_patient,
        {f"fluid_{item.id}": "2500"},
    )

    save_fluid_balances(
        report_patient,
        {f"fluid_{item.id}": "3000"},
    )

    db.session.commit()

    assert item.value == 3000


def test_save_zero_fluid_balance(report_patient):
    item = report_patient.fluid_balances[0]

    save_fluid_balances(
        report_patient,
        {f"fluid_{item.id}": "0"},
    )

    db.session.commit()

    assert item.value == 0


@pytest.mark.parametrize("value", ["", "   "])
def test_clear_fluid_balance(report_patient, value):
    item = report_patient.fluid_balances[0]
    item.value = 2500

    db.session.commit()

    save_fluid_balances(
        report_patient,
        {f"fluid_{item.id}": value},
    )

    db.session.commit()

    assert item.value is None


def test_missing_field_preserves_value(report_patient):
    item = report_patient.fluid_balances[0]
    item.value = 2500

    db.session.commit()

    save_fluid_balances(
        report_patient,
        {},
    )

    db.session.commit()

    assert item.value == 2500


def test_save_additional_fluid_balance(report_patient):
    indicator = get_indicator_by_name("Дренажи")

    fluid_balance = add_fluid_indicator(
        report_patient,
        indicator.id,
    )

    db.session.commit()

    save_fluid_balances(
        report_patient,
        {f"fluid_{fluid_balance.id}": "350"},
    )

    db.session.commit()

    assert fluid_balance.value == 350


@pytest.mark.parametrize(
    "value",
    [
        "-100",
        "-1",
        "12.5",
        "12,5",
        "abc",
        "100 мл",
    ],
)
def test_invalid_fluid_balance_value(
    report_patient,
    value,
):
    item = report_patient.fluid_balances[0]

    with pytest.raises(ValueError):
        save_fluid_balances(
            report_patient,
            {f"fluid_{item.id}": value},
        )

    assert item.value is None


def test_invalid_value_prevents_partial_update(report_patient):
    first = report_patient.fluid_balances[0]
    second = report_patient.fluid_balances[1]

    first.value = 1000
    second.value = 500

    db.session.commit()

    with pytest.raises(ValueError):
        save_fluid_balances(
            report_patient,
            {
                f"fluid_{first.id}": "2500",
                f"fluid_{second.id}": "-100",
            },
        )

    assert first.value == 1000
    assert second.value == 500


def test_get_fluid_balance(report_patient):
    item = report_patient.fluid_balances[0]

    assert (
        get_fluid_balance(
            report_patient,
            item.id,
        )
        == item
    )


def test_get_nonexistent_fluid_balance(report_patient):
    assert (
        get_fluid_balance(
            report_patient,
            999999,
        )
        is None
    )


def test_cannot_get_fluid_balance_from_another_report(
    report_patient,
):
    item = report_patient.fluid_balances[0]

    new_report = create_report(
        report_date=date(2026, 12, 1),
        initial_count=1,
        admitted=0,
        transferred=0,
        deceased=0,
    )

    assert (
        get_fluid_balance(
            new_report.patients[0],
            item.id,
        )
        is None
    )


def test_new_report_does_not_copy_fluid_values(
    report_patient,
):
    for item in report_patient.fluid_balances:
        item.value = 1500

    db.session.commit()

    new_report = create_report(
        report_date=date(2026, 12, 1),
        initial_count=1,
        admitted=0,
        transferred=0,
        deceased=0,
    )

    new_patient = new_report.patients[0]

    assert len(new_patient.fluid_balances) == 3

    assert all(item.value is None for item in new_patient.fluid_balances)

    assert all(item.value == 1500 for item in report_patient.fluid_balances)


def test_new_report_does_not_copy_additional_indicators(
    report_patient,
):
    indicator = get_indicator_by_name("Дренажи")

    fluid_balance = add_fluid_indicator(
        report_patient,
        indicator.id,
    )

    fluid_balance.value = 350

    db.session.commit()

    new_report = create_report(
        report_date=date(2026, 12, 1),
        initial_count=1,
        admitted=0,
        transferred=0,
        deceased=0,
    )

    new_patient = new_report.patients[0]

    names = [item.name for item in new_patient.fluid_balances]

    assert names == [
        "ВВЕДЕНО",
        "ДИУРЕЗ",
        "ВЫДЕЛЕНО",
    ]

    assert len(report_patient.fluid_balances) == 4


def test_delete_patient_preserves_fluid_balances(
    patient,
    report_patient,
):
    item = report_patient.fluid_balances[0]
    item.value = 2500

    db.session.commit()

    item_id = item.id

    deactivate_patient(patient)
    delete_patient(patient)

    saved_item = db.session.get(
        FluidBalance,
        item_id,
    )

    assert saved_item is not None
    assert saved_item.value == 2500
    assert report_patient.patient_id is None
