from datetime import datetime

import pytest

from app.extensions import db
from app.models import Diary, User
from laboratory import services as laboratory_service
from laboratory.models import (
    LaboratoryAlias,
    LaboratoryCategory,
    LaboratoryIndicator,
    LaboratorySource,
)
from laboratory.services import (
    combine_laboratory_with_conclusions,
    create_laboratory_alias,
    create_laboratory_category,
    create_laboratory_indicator,
    delete_laboratory_alias,
    delete_laboratory_category,
    delete_laboratory_indicator,
    format_bacteriology_value,
    format_indicator_value,
    format_laboratory_results,
    generate_laboratory_ai_sections,
    get_category_indicators,
    get_indicator_aliases,
    get_laboratory_categories,
    save_laboratory_source,
    update_laboratory_alias,
    update_laboratory_category,
    update_laboratory_indicator,
)


@pytest.fixture
def app_context(app):
    with app.app_context():
        yield


@pytest.fixture
def category(app_context):
    return create_laboratory_category(
        name="Общий анализ крови",
        slug="cbc",
    )


@pytest.fixture
def second_category(app_context):
    return create_laboratory_category(
        name="Биохимический анализ крови",
        slug="biochemistry",
    )


@pytest.fixture
def indicator(category):
    return create_laboratory_indicator(
        category_id=category.id,
        name="Гемоглобин",
        code="HGB",
        unit="г/л",
        precision=0,
    )


@pytest.fixture
def second_indicator(second_category):
    return create_laboratory_indicator(
        category_id=second_category.id,
        name="Креатинин",
        code="CREA",
        unit="мкмоль/л",
        precision=0,
    )


@pytest.fixture
def alias(indicator):
    return create_laboratory_alias(
        indicator.id,
        "HGB",
    )


@pytest.fixture
def diary(app_context):
    user = User(
        username="laboratory_test_user",
        password="test-password",
    )

    db.session.add(user)
    db.session.flush()

    diary = Diary(
        user_id=user.id,
        number=1,
        created_at=datetime(2026, 11, 30, 10, 0),
    )

    db.session.add(diary)
    db.session.commit()

    return diary


@pytest.mark.parametrize(
    ("value", "precision", "expected"),
    [
        ("120.45", 0, "120"),
        ("120.5", 0, "121"),
        ("120.49", 0, "120"),
        ("120.55", 1, "120,6"),
        ("120.54", 1, "120,5"),
        ("1.235", 2, "1,24"),
        ("1.234", 2, "1,23"),
        ("1.2345", 3, "1,235"),
        ("1.2344", 3, "1,234"),
        ("120,5", 0, "121"),
        ("120,55", 1, "120,6"),
        ("1,235", 2, "1,24"),
        ("1,234", 2, "1,23"),
        ("5", 2, "5,00"),
        ("5.0", 2, "5,00"),
        ("5,0", 2, "5,00"),
        ("0", 0, "0"),
        ("0", 2, "0,00"),
        ("0.005", 2, "0,01"),
        ("0.004", 2, "0,00"),
        ("-1.25", 1, "-1,3"),
        ("-1.24", 1, "-1,2"),
        ("-1,25", 1, "-1,3"),
        ("<0.125", 2, "<0,13"),
        (">0.125", 2, ">0,13"),
        ("≤0.125", 2, "≤0,13"),
        ("≥0.125", 2, "≥0,13"),
        ("< 0,125", 2, "< 0,13"),
        ("> 10.55", 1, "> 10,6"),
        ("  12.55", 1, "  12,6"),
        ("12.55 мг/л", 1, "12,6 мг/л"),
        ("12,55 ммоль/л", 1, "12,6 ммоль/л"),
        ("12.55*", 1, "12,6*"),
        ("12.55 H", 1, "12,6 H"),
        ("12.55 L", 1, "12,6 L"),
    ],
)
def test_format_indicator_value(value, precision, expected):
    assert format_indicator_value(value, precision) == expected


@pytest.mark.parametrize(
    "value",
    [
        "12.345",
        "12,345",
        "<0.125",
        "Отрицательно",
        "Не обнаружено",
        "",
    ],
)
def test_format_indicator_without_precision(value):
    assert format_indicator_value(value, None) == value


@pytest.mark.parametrize(
    "value",
    [
        "",
        " ",
        "Отрицательно",
        "Положительно",
        "Не обнаружено",
        "Рост отсутствует",
        "—",
        "NaN",
        "Infinity",
    ],
)
def test_format_nonnumeric_indicator(value):
    assert format_indicator_value(value, 2) == value


def test_format_indicator_invalid_operation():
    value = "1234567890123456789012345678901234567890"

    assert format_indicator_value(value, 2) == value


@pytest.mark.parametrize(
    "value",
    [
        "",
        "Рост отсутствует",
        "Микроорганизмы не обнаружены",
        "Escherichia coli",
        "Staphylococcus epidermidis",
        "Отрицательно",
    ],
)
def test_format_bacteriology_without_antibiotics(value):
    assert format_bacteriology_value(value) == value


def test_format_bacteriology_sensitive():
    value = "Escherichia coli - (Меропенем /S/)"

    assert format_bacteriology_value(value) == (
        "Escherichia coli, чувствительность к - (Меропенем)"
    )


def test_format_bacteriology_multiple_sensitive():
    value = "Escherichia coli - (Меропенем /S/, Амикацин /S/, Цефепим /S/)"

    assert format_bacteriology_value(value) == (
        "Escherichia coli, чувствительность к - (Меропенем, Амикацин, Цефепим)"
    )


def test_format_bacteriology_intermediate():
    value = "Escherichia coli - (Цефепим /I/)"

    assert format_bacteriology_value(value) == (
        "Escherichia coli, умеренная чувствительность к - (Цефепим)"
    )


def test_format_bacteriology_multiple_intermediate():
    value = "Escherichia coli - (Цефепим /I/, Ципрофлоксацин /I/)"

    assert format_bacteriology_value(value) == (
        "Escherichia coli, умеренная чувствительность к - (Цефепим, Ципрофлоксацин)"
    )


def test_format_bacteriology_resistant():
    value = "Escherichia coli - (Меропенем /R/, Цефепим /R/)"

    assert format_bacteriology_value(value) == (
        "Escherichia coli, резистентность ко всем антибактериальным препаратам"
    )


def test_format_bacteriology_mixed_sensitivity():
    value = "Pseudomonas aeruginosa - (Меропенем /S/, Цефепим /I/, Цефтриаксон /R/)"

    assert format_bacteriology_value(value) == (
        "Pseudomonas aeruginosa, "
        "чувствительность к - (Меропенем), "
        "умеренная чувствительность к - (Цефепим)"
    )


def test_format_bacteriology_ignores_resistant_if_sensitive():
    value = "Escherichia coli - (Цефепим /R/, Меропенем /S/)"

    result = format_bacteriology_value(value)

    assert result == ("Escherichia coli, чувствительность к - (Меропенем)")

    assert "Цефепим" not in result


def test_format_bacteriology_ignores_resistant_if_intermediate():
    value = "Escherichia coli - (Цефепим /I/, Меропенем /R/)"

    assert format_bacteriology_value(value) == (
        "Escherichia coli, умеренная чувствительность к - (Цефепим)"
    )


def test_format_bacteriology_removes_sensitive_duplicates():
    value = "Escherichia coli - (Меропенем /S/, Амикацин /S/, Меропенем /S/)"

    assert format_bacteriology_value(value) == (
        "Escherichia coli, чувствительность к - (Меропенем, Амикацин)"
    )


def test_format_bacteriology_removes_intermediate_duplicates():
    value = "Escherichia coli - (Цефепим /I/, Амикацин /I/, Цефепим /I/)"

    assert format_bacteriology_value(value) == (
        "Escherichia coli, умеренная чувствительность к - (Цефепим, Амикацин)"
    )


def test_format_bacteriology_case_insensitive():
    value = "Escherichia coli - (Меропенем /s/, Цефепим /i/, Амикацин /r/)"

    assert format_bacteriology_value(value) == (
        "Escherichia coli, "
        "чувствительность к - (Меропенем), "
        "умеренная чувствительность к - (Цефепим)"
    )


def test_format_bacteriology_whitespace():
    value = "  Escherichia coli  -  (  Меропенем  / S / ,  Цефепим / I / )  "

    assert format_bacteriology_value(value) == (
        "Escherichia coli, "
        "чувствительность к - (Меропенем), "
        "умеренная чувствительность к - (Цефепим)"
    )


def test_format_bacteriology_multiline():
    value = "Escherichia coli - (\nМеропенем /S/,\nЦефепим /I/,\nАмикацин /R/\n)"

    assert format_bacteriology_value(value) == (
        "Escherichia coli, "
        "чувствительность к - (Меропенем), "
        "умеренная чувствительность к - (Цефепим)"
    )


def test_create_laboratory_category(app_context):
    category = create_laboratory_category(
        "Общий анализ крови",
        "cbc",
    )

    assert category.id is not None
    assert category.name == "Общий анализ крови"
    assert category.slug == "cbc"

    saved = db.session.get(
        LaboratoryCategory,
        category.id,
    )

    assert saved is not None


def test_get_laboratory_categories_empty(app_context):
    assert get_laboratory_categories() == []


def test_get_laboratory_categories(category, second_category):
    categories = get_laboratory_categories()

    assert {item.id for item in categories} == {
        category.id,
        second_category.id,
    }


def test_get_laboratory_categories_sorted(app_context):
    create_laboratory_category("CCC", "ccc")
    create_laboratory_category("AAA", "aaa")
    create_laboratory_category("BBB", "bbb")

    categories = get_laboratory_categories()

    assert [item.name for item in categories] == [
        "AAA",
        "BBB",
        "CCC",
    ]


def test_update_laboratory_category(category):
    category_id = category.id

    update_laboratory_category(
        category,
        "Новое название",
        "new_category",
    )

    db.session.expire_all()

    saved = db.session.get(
        LaboratoryCategory,
        category_id,
    )

    assert saved.name == "Новое название"
    assert saved.slug == "new_category"


def test_delete_laboratory_category(category):
    category_id = category.id

    delete_laboratory_category(category)

    assert (
        db.session.get(
            LaboratoryCategory,
            category_id,
        )
        is None
    )


def test_delete_category_preserves_other_categories(
    category,
    second_category,
):
    second_id = second_category.id

    delete_laboratory_category(category)

    assert (
        db.session.get(
            LaboratoryCategory,
            second_id,
        )
        is not None
    )


def test_create_laboratory_indicator(category):
    indicator = create_laboratory_indicator(
        category_id=category.id,
        name="Гемоглобин",
        code="HGB",
        unit="г/л",
        precision=0,
    )

    assert indicator.id is not None
    assert indicator.category_id == category.id
    assert indicator.name == "Гемоглобин"
    assert indicator.code == "HGB"
    assert indicator.unit == "г/л"
    assert indicator.precision == 0


def test_create_indicator_without_unit_and_precision(category):
    indicator = create_laboratory_indicator(
        category_id=category.id,
        name="Текстовый показатель",
        code="TEXT",
        unit=None,
        precision=None,
    )

    assert indicator.unit is None
    assert indicator.precision is None


def test_get_category_indicators_empty(category):
    assert get_category_indicators(category.id) == []


def test_get_category_indicators(category, indicator):
    indicators = get_category_indicators(category.id)

    assert len(indicators) == 1
    assert indicators[0].id == indicator.id


def test_get_category_indicators_sorted(category):
    for name, code in [
        ("CCC", "C"),
        ("AAA", "A"),
        ("BBB", "B"),
    ]:
        create_laboratory_indicator(
            category.id,
            name,
            code,
            "г/л",
            0,
        )

    indicators = get_category_indicators(category.id)

    assert [item.name for item in indicators] == [
        "AAA",
        "BBB",
        "CCC",
    ]


def test_get_category_indicators_filters_by_category(
    category,
    indicator,
    second_indicator,
):
    indicators = get_category_indicators(category.id)

    assert [item.id for item in indicators] == [
        indicator.id,
    ]


def test_get_indicators_nonexistent_category(app_context):
    assert get_category_indicators(999999) == []


def test_update_laboratory_indicator(
    indicator,
    second_category,
):
    indicator_id = indicator.id

    update_laboratory_indicator(
        indicator=indicator,
        category_id=second_category.id,
        name="Новое название",
        code="NEW",
        unit="ммоль/л",
        precision=2,
    )

    db.session.expire_all()

    saved = db.session.get(
        LaboratoryIndicator,
        indicator_id,
    )

    assert saved.category_id == second_category.id
    assert saved.name == "Новое название"
    assert saved.code == "NEW"
    assert saved.unit == "ммоль/л"
    assert saved.precision == 2


def test_update_indicator_removes_unit_and_precision(
    indicator,
    category,
):
    update_laboratory_indicator(
        indicator=indicator,
        category_id=category.id,
        name=indicator.name,
        code=indicator.code,
        unit=None,
        precision=None,
    )

    db.session.refresh(indicator)

    assert indicator.unit is None
    assert indicator.precision is None


def test_delete_laboratory_indicator(indicator):
    indicator_id = indicator.id

    delete_laboratory_indicator(indicator)

    assert (
        db.session.get(
            LaboratoryIndicator,
            indicator_id,
        )
        is None
    )


def test_delete_indicator_preserves_category(
    indicator,
    category,
):
    category_id = category.id

    delete_laboratory_indicator(indicator)

    assert (
        db.session.get(
            LaboratoryCategory,
            category_id,
        )
        is not None
    )


def test_delete_indicator_preserves_other_indicators(
    indicator,
    second_indicator,
):
    second_id = second_indicator.id

    delete_laboratory_indicator(indicator)

    assert (
        db.session.get(
            LaboratoryIndicator,
            second_id,
        )
        is not None
    )


def test_create_laboratory_alias(indicator):
    alias = create_laboratory_alias(
        indicator.id,
        "Гемоглобин HGB",
    )

    assert alias.id is not None
    assert alias.indicator_id == indicator.id
    assert alias.alias == "Гемоглобин HGB"


def test_get_indicator_aliases_empty(indicator):
    assert get_indicator_aliases(indicator.id) == []


def test_get_indicator_aliases(indicator, alias):
    aliases = get_indicator_aliases(indicator.id)

    assert len(aliases) == 1
    assert aliases[0].id == alias.id


def test_get_indicator_aliases_sorted(indicator):
    for alias_text in ["CCC", "AAA", "BBB"]:
        create_laboratory_alias(
            indicator.id,
            alias_text,
        )

    aliases = get_indicator_aliases(indicator.id)

    assert [item.alias for item in aliases] == [
        "AAA",
        "BBB",
        "CCC",
    ]


def test_get_indicator_aliases_filters_by_indicator(
    indicator,
    second_indicator,
    alias,
):
    create_laboratory_alias(
        second_indicator.id,
        "Creatinine",
    )

    aliases = get_indicator_aliases(indicator.id)

    assert [item.id for item in aliases] == [alias.id]


def test_get_aliases_nonexistent_indicator(app_context):
    assert get_indicator_aliases(999999) == []


def test_update_laboratory_alias(indicator, alias):
    alias_id = alias.id

    update_laboratory_alias(
        alias,
        indicator.id,
        "Hemoglobin",
    )

    db.session.expire_all()

    saved = db.session.get(LaboratoryAlias, alias_id)

    assert saved.alias == "Hemoglobin"
    assert saved.indicator_id == indicator.id


def test_update_alias_changes_indicator(
    alias,
    second_indicator,
):
    alias_id = alias.id

    update_laboratory_alias(
        alias,
        second_indicator.id,
        "Creatinine",
    )

    db.session.expire_all()

    saved = db.session.get(LaboratoryAlias, alias_id)

    assert saved.indicator_id == second_indicator.id
    assert saved.alias == "Creatinine"


def test_delete_laboratory_alias(alias):
    alias_id = alias.id

    delete_laboratory_alias(alias)

    assert (
        db.session.get(
            LaboratoryAlias,
            alias_id,
        )
        is None
    )


def test_delete_alias_preserves_indicator(indicator, alias):
    indicator_id = indicator.id

    delete_laboratory_alias(alias)

    assert (
        db.session.get(
            LaboratoryIndicator,
            indicator_id,
        )
        is not None
    )


def test_delete_alias_preserves_other_aliases(
    indicator,
    alias,
):
    second_alias = create_laboratory_alias(
        indicator.id,
        "Hemoglobin",
    )

    second_id = second_alias.id

    delete_laboratory_alias(alias)

    assert (
        db.session.get(
            LaboratoryAlias,
            second_id,
        )
        is not None
    )


def test_create_laboratory_source(diary):
    source = save_laboratory_source(
        diary_id=diary.id,
        source=None,
        source_text="Исходный текст",
        result_text="Обработанный текст",
        ai_conclusion="Заключение ИИ",
    )

    assert source.id is not None
    assert source.diary_id == diary.id
    assert source.source_text == "Исходный текст"
    assert source.result_text == "Обработанный текст"
    assert source.ai_conclusion == "Заключение ИИ"


def test_create_laboratory_source_without_ai(diary):
    source = save_laboratory_source(
        diary_id=diary.id,
        source=None,
        source_text="Исходный текст",
        result_text="Обработанный текст",
    )

    assert source.ai_conclusion == ""


def test_update_laboratory_source(diary):
    source = save_laboratory_source(
        diary_id=diary.id,
        source=None,
        source_text="Первоначальный текст",
        result_text="Первоначальный результат",
        ai_conclusion="Первоначальное заключение",
    )

    source_id = source.id

    updated = save_laboratory_source(
        diary_id=diary.id,
        source=source,
        source_text="Новый текст",
        result_text="Новый результат",
        ai_conclusion="Новое заключение",
    )

    assert updated.id == source_id

    db.session.expire_all()

    saved = db.session.get(
        LaboratorySource,
        source_id,
    )

    assert saved.source_text == "Новый текст"
    assert saved.result_text == "Новый результат"
    assert saved.ai_conclusion == "Новое заключение"


def test_update_laboratory_source_without_ai(diary):
    source = save_laboratory_source(
        diary_id=diary.id,
        source=None,
        source_text="Первоначальный текст",
        result_text="Первоначальный результат",
        ai_conclusion="Заключение ИИ",
    )

    updated = save_laboratory_source(
        diary_id=diary.id,
        source=source,
        source_text="Новый текст",
        result_text="Новый результат",
    )

    assert updated.ai_conclusion == ""


def test_update_laboratory_source_no_duplicate(diary):
    source = save_laboratory_source(
        diary_id=diary.id,
        source=None,
        source_text="Первый текст",
        result_text="Первый результат",
    )

    save_laboratory_source(
        diary_id=diary.id,
        source=source,
        source_text="Второй текст",
        result_text="Второй результат",
    )

    assert (
        LaboratorySource.query.filter_by(
            diary_id=diary.id,
        ).count()
        == 1
    )


def test_save_empty_laboratory_source(diary):
    source = save_laboratory_source(
        diary_id=diary.id,
        source=None,
        source_text="",
        result_text="",
        ai_conclusion="",
    )

    assert source.source_text == ""
    assert source.result_text == ""
    assert source.ai_conclusion == ""


def test_clear_laboratory_source(diary):
    source = save_laboratory_source(
        diary_id=diary.id,
        source=None,
        source_text="Исходный текст",
        result_text="Результат",
        ai_conclusion="Заключение",
    )

    updated = save_laboratory_source(
        diary_id=diary.id,
        source=source,
        source_text="",
        result_text="",
        ai_conclusion="",
    )

    assert updated.id == source.id
    assert updated.source_text == ""
    assert updated.result_text == ""
    assert updated.ai_conclusion == ""


def make_result(
    indicator,
    value,
    date="30.11.2026 10:00",
    category=None,
):
    return {
        "datetime": date,
        "category": (category if category is not None else indicator.category.slug),
        "indicator_id": indicator.id,
        "indicator": indicator.name,
        "code": indicator.code,
        "value": value,
        "unit": indicator.unit,
    }


def test_format_empty_laboratory_results(app_context):
    assert format_laboratory_results([]) == ""


def test_format_single_laboratory_result(indicator):
    results = [
        make_result(indicator, "120.5"),
    ]

    assert format_laboratory_results(results) == ("ОАК:\nГемоглобин — 121 г/л;")


def test_format_laboratory_dynamics(indicator):
    results = [
        make_result(
            indicator,
            "100",
            "28.11.2026 10:00",
        ),
        make_result(
            indicator,
            "110",
            "29.11.2026 10:00",
        ),
        make_result(
            indicator,
            "120",
            "30.11.2026 10:00",
        ),
    ]

    assert format_laboratory_results(results) == ("ОАК:\nГемоглобин — 100-110-120 г/л;")


def test_format_results_sorted_by_date(indicator):
    results = [
        make_result(
            indicator,
            "120",
            "30.11.2026 10:00",
        ),
        make_result(
            indicator,
            "100",
            "28.11.2026 10:00",
        ),
        make_result(
            indicator,
            "110",
            "29.11.2026 10:00",
        ),
    ]

    assert format_laboratory_results(results) == ("ОАК:\nГемоглобин — 100-110-120 г/л;")


def test_format_results_sorted_by_time(indicator):
    results = [
        make_result(
            indicator,
            "120",
            "30.11.2026 18:00",
        ),
        make_result(
            indicator,
            "100",
            "30.11.2026 08:00",
        ),
        make_result(
            indicator,
            "110",
            "30.11.2026 12:00",
        ),
    ]

    assert format_laboratory_results(results) == ("ОАК:\nГемоглобин — 100-110-120 г/л;")


def test_format_results_across_months(indicator):
    results = [
        make_result(
            indicator,
            "120",
            "01.12.2026 10:00",
        ),
        make_result(
            indicator,
            "110",
            "30.11.2026 10:00",
        ),
    ]

    assert format_laboratory_results(results) == ("ОАК:\nГемоглобин — 110-120 г/л;")


def test_format_multiple_categories(
    indicator,
    second_indicator,
):
    results = [
        make_result(second_indicator, "150"),
        make_result(indicator, "120"),
    ]

    assert format_laboratory_results(results) == (
        "ОАК:\nГемоглобин — 120 г/л;\n\nБ/х крови:\nКреатинин — 150 мкмоль/л;"
    )


def test_format_results_uses_database_unit(indicator):
    result = make_result(indicator, "120")
    result["unit"] = "Неправильная единица"

    assert format_laboratory_results([result]) == ("ОАК:\nГемоглобин — 120 г/л;")


def test_format_results_without_unit(category):
    indicator = create_laboratory_indicator(
        category.id,
        "Текстовый показатель",
        "TEXT",
        None,
        None,
    )

    results = [
        make_result(indicator, "Отрицательно"),
    ]

    assert format_laboratory_results(results) == (
        "ОАК:\nТекстовый показатель — Отрицательно;"
    )


def test_format_results_unknown_indicator(app_context):
    results = [
        {
            "datetime": "30.11.2026 10:00",
            "category": "cbc",
            "indicator_id": 999999,
            "indicator": "Неизвестный показатель",
            "code": "UNKNOWN",
            "value": "12.345",
            "unit": "г/л",
        },
    ]

    assert format_laboratory_results(results) == (
        "ОАК:\nНеизвестный показатель — 12.345;"
    )


def test_format_results_unknown_category(indicator):
    results = [
        make_result(
            indicator,
            "120",
            category="unknown",
        ),
    ]

    assert format_laboratory_results(results) == ""


def test_format_results_preserves_comparison_signs(
    indicator,
):
    results = [
        make_result(
            indicator,
            "<100.5",
            "29.11.2026 10:00",
        ),
        make_result(
            indicator,
            ">120.5",
            "30.11.2026 10:00",
        ),
    ]

    assert format_laboratory_results(results) == ("ОАК:\nГемоглобин — <101->121 г/л;")


def test_format_cbc_indicator_order(category):
    indicators = []

    for name, code in [
        ("Тромбоциты", "PLT"),
        ("Лейкоциты", "WBC"),
        ("Эритроциты", "RBC"),
        ("Гемоглобин", "HGB"),
        ("Гематокрит", "HCT"),
        ("СОЭ", "ESR"),
    ]:
        indicators.append(
            create_laboratory_indicator(
                category.id,
                name,
                code,
                None,
                0,
            )
        )

    results = [make_result(indicator, "10") for indicator in indicators]

    assert format_laboratory_results(results) == (
        "ОАК:\n"
        "Гемоглобин — 10;\n"
        "Эритроциты — 10;\n"
        "Лейкоциты — 10;\n"
        "Гематокрит — 10;\n"
        "Тромбоциты — 10;\n"
        "СОЭ — 10;"
    )


def test_format_unknown_code_after_known_codes(category):
    unknown = create_laboratory_indicator(
        category.id,
        "Дополнительный показатель",
        "EXTRA",
        None,
        0,
    )

    hgb = create_laboratory_indicator(
        category.id,
        "Гемоглобин",
        "HGB",
        "г/л",
        0,
    )

    results = [
        make_result(unknown, "5"),
        make_result(hgb, "120"),
    ]

    assert format_laboratory_results(results) == (
        "ОАК:\nГемоглобин — 120 г/л;\nДополнительный показатель — 5;"
    )


def test_format_biochemistry_indicator_order(
    second_category,
):
    indicators = []

    for name, code in [
        ("Креатинин", "CREA"),
        ("Мочевина", "UREA"),
        ("Глюкоза", "GLU"),
        ("Общий белок", "TP"),
    ]:
        indicators.append(
            create_laboratory_indicator(
                second_category.id,
                name,
                code,
                None,
                0,
            )
        )

    results = [make_result(indicator, "10") for indicator in indicators]

    assert format_laboratory_results(results) == (
        "Б/х крови:\nОбщий белок — 10;\nГлюкоза — 10;\nМочевина — 10;\nКреатинин — 10;"
    )


def test_format_coagulogram_indicator_order(app_context):
    category = create_laboratory_category(
        "Коагулограмма",
        "coagulogram",
    )

    indicators = []

    for name, code in [
        ("МНО", "INR"),
        ("Фибриноген", "FIB"),
        ("АЧТВ", "APTT"),
    ]:
        indicators.append(
            create_laboratory_indicator(
                category.id,
                name,
                code,
                None,
                1,
            )
        )

    results = [make_result(indicator, "10") for indicator in indicators]

    assert format_laboratory_results(results) == (
        "Коагулограмма:\nАЧТВ — 10,0;\nФибриноген — 10,0;\nМНО — 10,0;"
    )


@pytest.mark.parametrize(
    "code",
    [
        "BAND",
        "SEG",
        "LYM",
        "MON",
        "META",
        "MYELO",
    ],
)
def test_format_manual_differential(category, code):
    indicator = create_laboratory_indicator(
        category.id,
        "Показатель лейкоформулы",
        code,
        "%",
        0,
    )

    results = [
        make_result(indicator, "10"),
    ]

    assert format_laboratory_results(results) == (
        "Подсчет лейкоформулы:\nПоказатель лейкоформулы — 10 %;"
    )


def test_format_manual_differential_separate_from_cbc(
    category,
    indicator,
):
    band = create_laboratory_indicator(
        category.id,
        "Палочкоядерные",
        "BAND",
        "%",
        0,
    )

    results = [
        make_result(band, "5"),
        make_result(indicator, "120"),
    ]

    assert format_laboratory_results(results) == (
        "ОАК:\nГемоглобин — 120 г/л;\n\nПодсчет лейкоформулы:\nПалочкоядерные — 5 %;"
    )


def test_format_manual_differential_order(category):
    indicators = []

    for name, code in [
        ("Моноциты", "MON"),
        ("Лимфоциты", "LYM"),
        ("Сегментоядерные", "SEG"),
        ("Палочкоядерные", "BAND"),
    ]:
        indicators.append(
            create_laboratory_indicator(
                category.id,
                name,
                code,
                "%",
                0,
            )
        )

    results = [make_result(indicator, "10") for indicator in indicators]

    assert format_laboratory_results(results) == (
        "Подсчет лейкоформулы:\n"
        "Палочкоядерные — 10 %;\n"
        "Сегментоядерные — 10 %;\n"
        "Лимфоциты — 10 %;\n"
        "Моноциты — 10 %;"
    )


@pytest.fixture
def bacteriology_indicator(app_context):
    category = create_laboratory_category(
        "Бактериологические исследования",
        "bacteriology",
    )

    return create_laboratory_indicator(
        category.id,
        "Кровь на стерильность",
        "BLOOD_CULTURE",
        None,
        None,
    )


def test_format_bacteriology_results(bacteriology_indicator):
    results = [
        make_result(
            bacteriology_indicator,
            "Рост отсутствует",
        ),
    ]

    assert format_laboratory_results(results) == (
        "Бактериологические исследования:\n"
        "Кровь на стерильность от 30.11.2026 — "
        "Рост отсутствует;"
    )


def test_format_bacteriology_with_sensitivity(
    bacteriology_indicator,
):
    results = [
        make_result(
            bacteriology_indicator,
            "Escherichia coli - (Меропенем /S/)",
        ),
    ]

    assert format_laboratory_results(results) == (
        "Бактериологические исследования:\n"
        "Кровь на стерильность от 30.11.2026 — "
        "Escherichia coli, "
        "чувствительность к - (Меропенем);"
    )


def test_format_bacteriology_results_sorted(
    bacteriology_indicator,
):
    results = [
        make_result(
            bacteriology_indicator,
            "Второй результат",
            "30.11.2026 10:00",
        ),
        make_result(
            bacteriology_indicator,
            "Первый результат",
            "29.11.2026 10:00",
        ),
    ]

    assert format_laboratory_results(results) == (
        "Бактериологические исследования:\n"
        "Кровь на стерильность от 29.11.2026 — "
        "Первый результат;\n"
        "Кровь на стерильность от 30.11.2026 — "
        "Второй результат;"
    )


def test_format_bacteriology_after_other_categories(
    indicator,
    bacteriology_indicator,
):
    results = [
        make_result(
            bacteriology_indicator,
            "Рост отсутствует",
        ),
        make_result(indicator, "120"),
    ]

    assert format_laboratory_results(results) == (
        "ОАК:\n"
        "Гемоглобин — 120 г/л;\n\n"
        "Бактериологические исследования:\n"
        "Кровь на стерильность от 30.11.2026 — "
        "Рост отсутствует;"
    )


@pytest.fixture
def mock_laboratory_parser(monkeypatch):
    def configure(results):
        monkeypatch.setattr(
            laboratory_service,
            "parse_laboratory_text",
            lambda text: results,
        )

    return configure


def test_generate_ai_sections_empty(
    app_context,
    mock_laboratory_parser,
):
    mock_laboratory_parser([])

    assert generate_laboratory_ai_sections("") == {}


def test_generate_ai_sections_cbc(
    indicator,
    mock_laboratory_parser,
):
    mock_laboratory_parser(
        [
            make_result(indicator, "120"),
        ]
    )

    assert generate_laboratory_ai_sections("Текст") == {
        "ОАК": "30.11.2026 10:00: Гемоглобин — 120 г/л",
    }


def test_generate_ai_sections_preserves_precision(
    indicator,
    mock_laboratory_parser,
):
    mock_laboratory_parser(
        [
            make_result(indicator, "120.567"),
        ]
    )

    assert generate_laboratory_ai_sections("Текст") == {
        "ОАК": ("30.11.2026 10:00: Гемоглобин — 120.567 г/л"),
    }


def test_generate_ai_sections_preserves_comparison(
    indicator,
    mock_laboratory_parser,
):
    mock_laboratory_parser(
        [
            make_result(indicator, "<120.567"),
        ]
    )

    assert generate_laboratory_ai_sections("Текст") == {
        "ОАК": ("30.11.2026 10:00: Гемоглобин — <120.567 г/л"),
    }


def test_generate_ai_sections_sorted_by_datetime(
    indicator,
    mock_laboratory_parser,
):
    mock_laboratory_parser(
        [
            make_result(
                indicator,
                "120",
                "30.11.2026 18:00",
            ),
            make_result(
                indicator,
                "100",
                "29.11.2026 10:00",
            ),
            make_result(
                indicator,
                "110",
                "30.11.2026 08:00",
            ),
        ]
    )

    assert generate_laboratory_ai_sections("Текст") == {
        "ОАК": (
            "29.11.2026 10:00: Гемоглобин — 100 г/л\n"
            "30.11.2026 08:00: Гемоглобин — 110 г/л\n"
            "30.11.2026 18:00: Гемоглобин — 120 г/л"
        ),
    }


def test_generate_ai_sections_multiple_categories(
    indicator,
    second_indicator,
    mock_laboratory_parser,
):
    mock_laboratory_parser(
        [
            make_result(second_indicator, "150"),
            make_result(indicator, "120"),
        ]
    )

    sections = generate_laboratory_ai_sections("Текст")

    assert list(sections) == ["ОАК", "Б/х крови"]

    assert sections["ОАК"] == ("30.11.2026 10:00: Гемоглобин — 120 г/л")

    assert sections["Б/х крови"] == ("30.11.2026 10:00: Креатинин — 150 мкмоль/л")


def test_generate_ai_sections_without_unit(
    category,
    mock_laboratory_parser,
):
    indicator = create_laboratory_indicator(
        category.id,
        "Текстовый показатель",
        "TEXT",
        None,
        None,
    )

    mock_laboratory_parser(
        [
            make_result(indicator, "Отрицательно"),
        ]
    )

    assert generate_laboratory_ai_sections("Текст") == {
        "ОАК": ("30.11.2026 10:00: Текстовый показатель — Отрицательно"),
    }


def test_generate_ai_sections_unknown_indicator(
    app_context,
    mock_laboratory_parser,
):
    mock_laboratory_parser(
        [
            {
                "datetime": "30.11.2026 10:00",
                "category": "cbc",
                "indicator_id": 999999,
                "indicator": "Неизвестный показатель",
                "code": "UNKNOWN",
                "value": "12.345",
                "unit": "г/л",
            },
        ]
    )

    assert generate_laboratory_ai_sections("Текст") == {
        "ОАК": ("30.11.2026 10:00: Неизвестный показатель — 12.345"),
    }


def test_generate_ai_sections_unknown_category(
    indicator,
    mock_laboratory_parser,
):
    mock_laboratory_parser(
        [
            make_result(
                indicator,
                "120",
                category="unknown",
            ),
        ]
    )

    assert generate_laboratory_ai_sections("Текст") == {}


def test_generate_ai_sections_manual_differential(
    category,
    indicator,
    mock_laboratory_parser,
):
    band = create_laboratory_indicator(
        category.id,
        "Палочкоядерные",
        "BAND",
        "%",
        0,
    )

    mock_laboratory_parser(
        [
            make_result(indicator, "120"),
            make_result(band, "5"),
        ]
    )

    sections = generate_laboratory_ai_sections("Текст")

    assert list(sections) == ["ОАК"]

    assert sections["ОАК"] == (
        "30.11.2026 10:00: Гемоглобин — 120 г/л\n30.11.2026 10:00: Палочкоядерные — 5 %"
    )


def test_generate_ai_sections_bacteriology(
    bacteriology_indicator,
    mock_laboratory_parser,
):
    value = "Escherichia coli - (Меропенем /S/)"

    mock_laboratory_parser(
        [
            make_result(
                bacteriology_indicator,
                value,
            ),
        ]
    )

    assert generate_laboratory_ai_sections("Текст") == {
        "Бактериологические исследования": (
            "30.11.2026 10:00: "
            "Кровь на стерильность — "
            "Escherichia coli - (Меропенем /S/)"
        ),
    }


def test_generate_ai_sections_coagulogram(
    app_context,
    mock_laboratory_parser,
):
    category = create_laboratory_category(
        "Коагулограмма",
        "coagulogram",
    )

    indicator = create_laboratory_indicator(
        category.id,
        "АЧТВ",
        "APTT",
        "сек",
        1,
    )

    mock_laboratory_parser(
        [
            make_result(indicator, "35.55"),
        ]
    )

    assert generate_laboratory_ai_sections("Текст") == {
        "Коагулограмма": ("30.11.2026 10:00: АЧТВ — 35.55 сек"),
    }


@pytest.mark.parametrize(
    "ai_conclusion",
    [
        "",
        None,
        " ",
        "\n\n",
        "\t",
    ],
)
def test_combine_without_ai_conclusion(ai_conclusion):
    result_text = "ОАК:\nГемоглобин — 120 г/л;"

    assert (
        combine_laboratory_with_conclusions(
            result_text,
            ai_conclusion,
        )
        == result_text
    )


def test_combine_without_laboratory_sections():
    result_text = "Произвольный лабораторный текст"

    assert (
        combine_laboratory_with_conclusions(
            result_text,
            "ОАК:\nЗаключение.",
        )
        == result_text
    )


def test_combine_empty_laboratory_text():
    assert (
        combine_laboratory_with_conclusions(
            "",
            "ОАК:\nЗаключение.",
        )
        == ""
    )


def test_combine_single_section():
    result_text = "ОАК:\nГемоглобин — 120 г/л;"

    ai_conclusion = "ОАК:\nУмеренное снижение гемоглобина."

    assert combine_laboratory_with_conclusions(
        result_text,
        ai_conclusion,
    ) == ("ОАК:\nГемоглобин — 120 г/л;\nУмеренное снижение гемоглобина.")


def test_combine_multiple_sections():
    result_text = "ОАК:\nГемоглобин — 120 г/л;\n\nБ/х крови:\nКреатинин — 150 мкмоль/л;"

    ai_conclusion = "ОАК:\nЗаключение по ОАК.\n\nБ/х крови:\nЗаключение по биохимии."

    assert combine_laboratory_with_conclusions(
        result_text,
        ai_conclusion,
    ) == (
        "ОАК:\n"
        "Гемоглобин — 120 г/л;\n"
        "Заключение по ОАК.\n\n"
        "Б/х крови:\n"
        "Креатинин — 150 мкмоль/л;\n"
        "Заключение по биохимии."
    )


def test_combine_conclusions_in_different_order():
    result_text = "ОАК:\nГемоглобин — 120 г/л;\n\nБ/х крови:\nКреатинин — 150 мкмоль/л;"

    ai_conclusion = "Б/х крови:\nЗаключение по биохимии.\n\nОАК:\nЗаключение по ОАК."

    assert combine_laboratory_with_conclusions(
        result_text,
        ai_conclusion,
    ) == (
        "ОАК:\n"
        "Гемоглобин — 120 г/л;\n"
        "Заключение по ОАК.\n\n"
        "Б/х крови:\n"
        "Креатинин — 150 мкмоль/л;\n"
        "Заключение по биохимии."
    )


def test_combine_missing_conclusion_for_section():
    result_text = "ОАК:\nГемоглобин — 120 г/л;\n\nБ/х крови:\nКреатинин — 150 мкмоль/л;"

    ai_conclusion = "ОАК:\nЗаключение по ОАК."

    assert combine_laboratory_with_conclusions(
        result_text,
        ai_conclusion,
    ) == (
        "ОАК:\n"
        "Гемоглобин — 120 г/л;\n"
        "Заключение по ОАК.\n\n"
        "Б/х крови:\n"
        "Креатинин — 150 мкмоль/л;"
    )


def test_combine_ignores_extra_conclusion_section():
    result_text = "ОАК:\nГемоглобин — 120 г/л;"

    ai_conclusion = "ОАК:\nЗаключение по ОАК.\n\nКоагулограмма:\nЛишнее заключение."

    assert combine_laboratory_with_conclusions(
        result_text,
        ai_conclusion,
    ) == ("ОАК:\nГемоглобин — 120 г/л;\nЗаключение по ОАК.")


def test_combine_empty_section_conclusion():
    result_text = "ОАК:\nГемоглобин — 120 г/л;"

    assert (
        combine_laboratory_with_conclusions(
            result_text,
            "ОАК:\n   ",
        )
        == result_text
    )


def test_combine_unstructured_ai_conclusion():
    result_text = "ОАК:\nГемоглобин — 120 г/л;"

    assert (
        combine_laboratory_with_conclusions(
            result_text,
            "Заключение без заголовка.",
        )
        == result_text
    )


@pytest.mark.parametrize(
    "manual_diff_name",
    [
        "Подсчет лейкоформулы",
        "Подсчёт лейкоформулы",
    ],
)
def test_combine_cbc_and_manual_differential(
    manual_diff_name,
):
    result_text = (
        f"ОАК:\nГемоглобин — 120 г/л;\n\n{manual_diff_name}:\nПалочкоядерные — 5 %;"
    )

    ai_conclusion = "ОАК:\nОбщее заключение по анализу крови."

    assert combine_laboratory_with_conclusions(
        result_text,
        ai_conclusion,
    ) == (
        "ОАК:\n"
        "Гемоглобин — 120 г/л;\n\n"
        f"{manual_diff_name}:\n"
        "Палочкоядерные — 5 %;\n"
        "Общее заключение по анализу крови."
    )


def test_combine_manual_differential_without_cbc():
    result_text = "Подсчет лейкоформулы:\nПалочкоядерные — 5 %;"

    ai_conclusion = "ОАК:\nЗаключение по лейкоформуле."

    assert combine_laboratory_with_conclusions(
        result_text,
        ai_conclusion,
    ) == ("Подсчет лейкоформулы:\nПалочкоядерные — 5 %;\nЗаключение по лейкоформуле.")


def test_combine_cbc_manual_diff_and_biochemistry():
    result_text = (
        "ОАК:\n"
        "Гемоглобин — 120 г/л;\n\n"
        "Подсчет лейкоформулы:\n"
        "Палочкоядерные — 5 %;\n\n"
        "Б/х крови:\n"
        "Креатинин — 150 мкмоль/л;"
    )

    ai_conclusion = "ОАК:\nЗаключение по ОАК.\n\nБ/х крови:\nЗаключение по биохимии."

    assert combine_laboratory_with_conclusions(
        result_text,
        ai_conclusion,
    ) == (
        "ОАК:\n"
        "Гемоглобин — 120 г/л;\n\n"
        "Подсчет лейкоформулы:\n"
        "Палочкоядерные — 5 %;\n"
        "Заключение по ОАК.\n\n"
        "Б/х крови:\n"
        "Креатинин — 150 мкмоль/л;\n"
        "Заключение по биохимии."
    )


def test_combine_multiline_conclusion():
    result_text = "ОАК:\nГемоглобин — 120 г/л;"

    ai_conclusion = "ОАК:\nПервая строка заключения.\nВторая строка заключения."

    assert combine_laboratory_with_conclusions(
        result_text,
        ai_conclusion,
    ) == (
        "ОАК:\n"
        "Гемоглобин — 120 г/л;\n"
        "Первая строка заключения.\n"
        "Вторая строка заключения."
    )


@pytest.mark.parametrize(
    "section_name",
    [
        "Коагулограмма",
        "Б/х крови",
        "Бактериологические исследования",
    ],
)
def test_combine_other_sections(section_name):
    result_text = f"{section_name}:\nРезультат исследования;"

    ai_conclusion = f"{section_name}:\nЗаключение."

    assert combine_laboratory_with_conclusions(
        result_text,
        ai_conclusion,
    ) == (f"{section_name}:\nРезультат исследования;\nЗаключение.")


def test_combine_header_with_inline_conclusion():
    result_text = "ОАК:\nГемоглобин — 120 г/л;"

    ai_conclusion = "ОАК: Заключение."

    assert combine_laboratory_with_conclusions(
        result_text,
        ai_conclusion,
    ) == ("ОАК:\nГемоглобин — 120 г/л;\nЗаключение.")


def test_format_laboratory_dynamics_with_mixed_decimal_separators(
    category,
):
    indicator = create_laboratory_indicator(
        category_id=category.id,
        name="Гемоглобин",
        code="HGB",
        unit="г/л",
        precision=1,
    )

    results = [
        make_result(indicator, "90", "26.11.2026 10:00"),
        make_result(indicator, "72.0", "27.11.2026 10:00"),
        make_result(indicator, "68,0", "28.11.2026 10:00"),
        make_result(indicator, "82.05", "29.11.2026 10:00"),
        make_result(indicator, "69,04", "30.11.2026 10:00"),
    ]

    assert format_laboratory_results(results) == (
        "ОАК:\nГемоглобин — 90,0-72,0-68,0-82,1-69,0 г/л;"
    )
