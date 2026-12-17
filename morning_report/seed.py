from app.extensions import db
from morning_report.models import FluidBalanceIndicator


def seed_fluid_balance_indicators():
    """Заполняет справочник показателей гидробаланса."""

    indicators = [
        ("ВВЕДЕНО", True),
        ("ДИУРЕЗ", True),
        ("ВЫДЕЛЕНО", True),
        ("Дренажи", False),
        ("Назогастральный зонд", False),
        ("Ультрафильтрация", False),
        ("Стул", False),
        ("Рвота", False),
        ("Кровопотеря", False),
        ("Плевральный дренаж", False),
        ("Нефростома", False),
        ("Цистостома", False),
        ("Илеостома", False),
        ("Колостома", False),
    ]

    for position, (name, is_default) in enumerate(
        indicators,
        start=1,
    ):
        indicator = FluidBalanceIndicator.query.filter_by(
            name=name,
        ).first()

        if indicator is None:
            db.session.add(
                FluidBalanceIndicator(
                    name=name,
                    is_default=is_default,
                    position=position,
                )
            )

    db.session.commit()
