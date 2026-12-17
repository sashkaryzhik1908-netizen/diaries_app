from datetime import datetime

import pytest

from app.extensions import db
from app.models import Diary, User
from instrumental.models import (
    InstrumentalAlias,
    InstrumentalIndicator,
    InstrumentalSource,
)
from instrumental.services import (
    create_instrumental_alias,
    create_instrumental_indicator,
    delete_instrumental_alias,
    delete_instrumental_indicator,
    generate_instrumental_text,
    get_indicator_aliases,
    save_instrumental_source,
    update_instrumental_alias,
    update_instrumental_indicator,
)


@pytest.fixture
def app_context(app):
    with app.app_context():
        yield


@pytest.fixture
def indicator(app_context):
    return create_instrumental_indicator("УЗИ органов брюшной полости")


@pytest.fixture
def second_indicator(app_context):
    return create_instrumental_indicator("Рентгенография ОГК")


@pytest.fixture
def alias(indicator):
    return create_instrumental_alias(
        indicator.id,
        "УЗИ ОБП",
    )


@pytest.fixture
def diary(app_context):
    user = User(
        username="instrumental_test_user",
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


def test_create_instrumental_indicator(app_context):
    indicator = create_instrumental_indicator("Эхокардиография")

    assert indicator.id is not None
    assert indicator.name == "Эхокардиография"

    saved = db.session.get(
        InstrumentalIndicator,
        indicator.id,
    )

    assert saved is not None
    assert saved.name == "Эхокардиография"


def test_update_instrumental_indicator(indicator):
    indicator_id = indicator.id

    update_instrumental_indicator(
        indicator,
        "УЗИ брюшной полости",
    )

    db.session.expire_all()

    saved = db.session.get(
        InstrumentalIndicator,
        indicator_id,
    )

    assert saved.name == "УЗИ брюшной полости"


def test_delete_instrumental_indicator(indicator):
    indicator_id = indicator.id

    delete_instrumental_indicator(indicator)

    assert (
        db.session.get(
            InstrumentalIndicator,
            indicator_id,
        )
        is None
    )


def test_delete_indicator_preserves_other_indicators(
    indicator,
    second_indicator,
):
    second_id = second_indicator.id

    delete_instrumental_indicator(indicator)

    assert (
        db.session.get(
            InstrumentalIndicator,
            second_id,
        )
        is not None
    )


def test_create_instrumental_alias(indicator):
    alias = create_instrumental_alias(
        indicator.id,
        "УЗИ ОБП",
    )

    assert alias.id is not None
    assert alias.indicator_id == indicator.id
    assert alias.alias == "УЗИ ОБП"

    saved = db.session.get(InstrumentalAlias, alias.id)

    assert saved is not None
    assert saved.alias == "УЗИ ОБП"


def test_get_indicator_aliases_empty(indicator):
    assert get_indicator_aliases(indicator.id) == []


def test_get_indicator_aliases(indicator, alias):
    aliases = get_indicator_aliases(indicator.id)

    assert len(aliases) == 1
    assert aliases[0].id == alias.id


def test_get_indicator_aliases_sorted(indicator):
    create_instrumental_alias(indicator.id, "C")
    create_instrumental_alias(indicator.id, "A")
    create_instrumental_alias(indicator.id, "B")

    aliases = get_indicator_aliases(indicator.id)

    assert [item.alias for item in aliases] == [
        "A",
        "B",
        "C",
    ]


def test_get_indicator_aliases_filters_by_indicator(
    indicator,
    second_indicator,
    alias,
):
    create_instrumental_alias(
        second_indicator.id,
        "Рентген ОГК",
    )

    aliases = get_indicator_aliases(indicator.id)

    assert len(aliases) == 1
    assert aliases[0].id == alias.id


def test_get_aliases_for_nonexistent_indicator(app_context):
    assert get_indicator_aliases(999999) == []


def test_update_instrumental_alias(alias, indicator):
    alias_id = alias.id

    update_instrumental_alias(
        alias,
        indicator.id,
        "Ультразвуковое исследование ОБП",
    )

    db.session.expire_all()

    saved = db.session.get(InstrumentalAlias, alias_id)

    assert saved.alias == "Ультразвуковое исследование ОБП"
    assert saved.indicator_id == indicator.id


def test_update_alias_changes_indicator(
    alias,
    second_indicator,
):
    alias_id = alias.id

    update_instrumental_alias(
        alias,
        second_indicator.id,
        "Рентген ОГК",
    )

    db.session.expire_all()

    saved = db.session.get(InstrumentalAlias, alias_id)

    assert saved.indicator_id == second_indicator.id
    assert saved.alias == "Рентген ОГК"


def test_delete_instrumental_alias(alias):
    alias_id = alias.id

    delete_instrumental_alias(alias)

    assert (
        db.session.get(
            InstrumentalAlias,
            alias_id,
        )
        is None
    )


def test_delete_alias_preserves_indicator(alias, indicator):
    indicator_id = indicator.id

    delete_instrumental_alias(alias)

    assert (
        db.session.get(
            InstrumentalIndicator,
            indicator_id,
        )
        is not None
    )


def test_delete_alias_preserves_other_aliases(indicator, alias):
    second_alias = create_instrumental_alias(
        indicator.id,
        "Ультразвуковое исследование",
    )

    second_id = second_alias.id

    delete_instrumental_alias(alias)

    assert (
        db.session.get(
            InstrumentalAlias,
            second_id,
        )
        is not None
    )


def test_create_instrumental_source(diary):
    source = save_instrumental_source(
        diary_id=diary.id,
        source=None,
        source_text="Исходный текст",
        result_text="Обработанный текст",
    )

    assert source.id is not None
    assert source.diary_id == diary.id
    assert source.source_text == "Исходный текст"
    assert source.result_text == "Обработанный текст"

    saved = db.session.get(
        InstrumentalSource,
        source.id,
    )

    assert saved is not None


def test_update_instrumental_source(diary):
    source = save_instrumental_source(
        diary_id=diary.id,
        source=None,
        source_text="Первоначальный текст",
        result_text="Первоначальный результат",
    )

    source_id = source.id

    updated = save_instrumental_source(
        diary_id=diary.id,
        source=source,
        source_text="Новый исходный текст",
        result_text="Новый результат",
    )

    assert updated.id == source_id

    db.session.expire_all()

    saved = db.session.get(
        InstrumentalSource,
        source_id,
    )

    assert saved.source_text == "Новый исходный текст"
    assert saved.result_text == "Новый результат"


def test_update_source_does_not_create_duplicate(diary):
    source = save_instrumental_source(
        diary_id=diary.id,
        source=None,
        source_text="Первый текст",
        result_text="Первый результат",
    )

    save_instrumental_source(
        diary_id=diary.id,
        source=source,
        source_text="Второй текст",
        result_text="Второй результат",
    )

    assert (
        InstrumentalSource.query.filter_by(
            diary_id=diary.id,
        ).count()
        == 1
    )


def test_save_empty_instrumental_source(diary):
    source = save_instrumental_source(
        diary_id=diary.id,
        source=None,
        source_text="",
        result_text="",
    )

    assert source.source_text == ""
    assert source.result_text == ""


def test_clear_existing_instrumental_source(diary):
    source = save_instrumental_source(
        diary_id=diary.id,
        source=None,
        source_text="Исходный текст",
        result_text="Заключение",
    )

    updated = save_instrumental_source(
        diary_id=diary.id,
        source=source,
        source_text="",
        result_text="",
    )

    assert updated.id == source.id
    assert updated.source_text == ""
    assert updated.result_text == ""


@pytest.mark.parametrize("source_text", ["", None])
def test_generate_empty_instrumental_text(source_text):
    assert generate_instrumental_text(source_text) == ""


@pytest.mark.parametrize(
    "source_text",
    [
        " ",
        "\n\n",
        "Произвольный текст",
        "Заключение: Без патологии.",
        "УЗИ ОБП",
        "УЗИ ОБП (30.11)",
        "УЗИ ОБП (2026-11-30)",
    ],
)
def test_generate_without_valid_headers(
    app_context,
    source_text,
):
    assert generate_instrumental_text(source_text) == ""


@pytest.mark.parametrize(
    "header",
    [
        "УЗИ ОБП (30.11.2026)",
        "УЗИ ОБП (30.11.2026 10:30)",
        "**УЗИ ОБП (30.11.2026)**",
        "**УЗИ ОБП (30.11.2026 10:30)**",
        "  УЗИ ОБП (30.11.2026)  ",
    ],
)
def test_generate_header_formats(app_context, header):
    source_text = f"{header}\nЗаключение: Без патологии."

    result = generate_instrumental_text(source_text)

    assert result == ("По данным УЗИ ОБП от 30.11.2026: Без патологии.")


def test_generate_removes_study_time(app_context):
    source_text = "ЭКГ (30.11.2026 14:35)\nЗаключение: Синусовый ритм."

    result = generate_instrumental_text(source_text)

    assert result == ("По данным ЭКГ от 30.11.2026: Синусовый ритм.")

    assert "14:35" not in result


@pytest.mark.parametrize(
    "prefix",
    [
        "Заключение:",
        "ЗАКЛЮЧЕНИЕ:",
        "заключение:",
        "Заключение :",
        "Заключение  :  ",
    ],
)
def test_generate_conclusion_prefix(app_context, prefix):
    source_text = f"ЭКГ (30.11.2026)\nОписание исследования.\n{prefix} Синусовый ритм."

    result = generate_instrumental_text(source_text)

    assert result == ("По данным ЭКГ от 30.11.2026: Синусовый ритм.")


def test_generate_without_conclusion_prefix(app_context):
    source_text = "ЭКГ (30.11.2026)\nСинусовый ритм."

    assert generate_instrumental_text(source_text) == (
        "По данным ЭКГ от 30.11.2026: Синусовый ритм."
    )


def test_generate_multiline_conclusion(app_context):
    source_text = (
        "ЭКГ (30.11.2026)\n"
        "Заключение: Синусовый ритм.\n"
        "ЧСС 75 в минуту.\n"
        "ЭОС не отклонена."
    )

    assert generate_instrumental_text(source_text) == (
        "По данным ЭКГ от 30.11.2026: Синусовый ритм.\n"
        "ЧСС 75 в минуту.\n"
        "ЭОС не отклонена."
    )


@pytest.mark.parametrize(
    "block",
    [
        "",
        " ",
        "Заключение:",
        "Заключение:   ",
        "Заключение:\nВрач: Тестовый врач",
    ],
)
def test_generate_skips_empty_conclusions(
    app_context,
    block,
):
    source_text = f"ЭКГ (30.11.2026)\n{block}"

    assert generate_instrumental_text(source_text) == ""


@pytest.mark.parametrize(
    "doctor_line",
    [
        "Врач: Тестовый врач",
        "Врач Тестовый врач",
        "ВРАЧ: Тестовый врач",
        "врач: Тестовый врач",
        "Вр.: Тестовый врач",
        "Вр. Тестовый врач",
        "вр.: Тестовый врач",
    ],
)
def test_generate_removes_doctor(
    app_context,
    doctor_line,
):
    source_text = f"ЭКГ (30.11.2026)\nЗаключение: Синусовый ритм.\n{doctor_line}"

    result = generate_instrumental_text(source_text)

    assert result == ("По данным ЭКГ от 30.11.2026: Синусовый ритм.")


def test_generate_removes_doctor_on_same_line(app_context):
    source_text = "ЭКГ (30.11.2026)\nЗаключение: Синусовый ритм. Врач: Тестовый врач"

    assert generate_instrumental_text(source_text) == (
        "По данным ЭКГ от 30.11.2026: Синусовый ритм."
    )


def test_generate_uses_canonical_name(indicator):
    source_text = "УЗИ органов брюшной полости (30.11.2026)\nЗаключение: Без патологии."

    assert generate_instrumental_text(source_text) == (
        "По данным УЗИ органов брюшной полости от 30.11.2026: Без патологии."
    )


def test_generate_resolves_alias(alias):
    source_text = "УЗИ ОБП (30.11.2026)\nЗаключение: Без патологии."

    assert generate_instrumental_text(source_text) == (
        "По данным УЗИ органов брюшной полости от 30.11.2026: Без патологии."
    )


@pytest.mark.parametrize(
    "study_name",
    [
        "узи обп",
        "УЗИ ОБП",
        "Узи Обп",
        "УЗИ   ОБП",
        "УЗИ\tОБП",
        "УЗИ\u200b ОБП",
        "УЗИ\u00a0ОБП",
    ],
)
def test_generate_normalizes_alias(alias, study_name):
    source_text = f"{study_name} (30.11.2026)\nЗаключение: Без патологии."

    assert generate_instrumental_text(source_text) == (
        "По данным УЗИ органов брюшной полости от 30.11.2026: Без патологии."
    )


def test_generate_normalizes_canonical_name(indicator):
    source_text = (
        "узи  органов  брюшной  полости (30.11.2026)\nЗаключение: Без патологии."
    )

    assert generate_instrumental_text(source_text) == (
        "По данным УЗИ органов брюшной полости от 30.11.2026: Без патологии."
    )


@pytest.mark.parametrize(
    "study_name",
    [
        "УЗИ лёгких",
        "УЗИ легких",
        "узи лёгких",
        "УЗИ ЛЕГКИХ",
    ],
)
def test_generate_normalizes_letter_yo(
    app_context,
    study_name,
):
    create_instrumental_indicator("УЗИ лёгких")

    source_text = f"{study_name} (30.11.2026)\nЗаключение: Без патологии."

    assert generate_instrumental_text(source_text) == (
        "По данным УЗИ лёгких от 30.11.2026: Без патологии."
    )


def test_generate_preserves_unknown_study_name(app_context):
    source_text = "Неизвестное исследование (30.11.2026)\nЗаключение: Без патологии."

    assert generate_instrumental_text(source_text) == (
        "По данным Неизвестное исследование от 30.11.2026: Без патологии."
    )


def test_generate_groups_identical_studies(app_context):
    source_text = (
        "ЭКГ (29.11.2026)\n"
        "Заключение: Первое заключение.\n\n"
        "ЭКГ (30.11.2026)\n"
        "Заключение: Второе заключение."
    )

    assert generate_instrumental_text(source_text) == (
        "По данным ЭКГ от 29.11.2026: Первое заключение.\n"
        "По данным ЭКГ от 30.11.2026: Второе заключение."
    )


def test_generate_sorts_studies_by_date(app_context):
    source_text = (
        "ЭКГ (30.11.2026)\n"
        "Заключение: Третье заключение.\n\n"
        "ЭКГ (28.11.2026)\n"
        "Заключение: Первое заключение.\n\n"
        "ЭКГ (29.11.2026)\n"
        "Заключение: Второе заключение."
    )

    assert generate_instrumental_text(source_text) == (
        "По данным ЭКГ от 28.11.2026: Первое заключение.\n"
        "По данным ЭКГ от 29.11.2026: Второе заключение.\n"
        "По данным ЭКГ от 30.11.2026: Третье заключение."
    )


def test_generate_sorts_dates_across_months(app_context):
    source_text = (
        "ЭКГ (01.12.2026)\n"
        "Заключение: Второе заключение.\n\n"
        "ЭКГ (30.11.2026)\n"
        "Заключение: Первое заключение."
    )

    assert generate_instrumental_text(source_text) == (
        "По данным ЭКГ от 30.11.2026: Первое заключение.\n"
        "По данным ЭКГ от 01.12.2026: Второе заключение."
    )


def test_generate_separates_different_studies(app_context):
    source_text = (
        "ЭКГ (30.11.2026)\n"
        "Заключение: Синусовый ритм.\n\n"
        "УЗИ ОБП (30.11.2026)\n"
        "Заключение: Без патологии."
    )

    assert generate_instrumental_text(source_text) == (
        "По данным ЭКГ от 30.11.2026: Синусовый ритм.\n\n"
        "По данным УЗИ ОБП от 30.11.2026: Без патологии."
    )


def test_generate_groups_alias_and_canonical_name(alias):
    source_text = (
        "УЗИ ОБП (30.11.2026)\n"
        "Заключение: Второе заключение.\n\n"
        "УЗИ органов брюшной полости (29.11.2026)\n"
        "Заключение: Первое заключение."
    )

    assert generate_instrumental_text(source_text) == (
        "По данным УЗИ органов брюшной полости "
        "от 29.11.2026: Первое заключение.\n"
        "По данным УЗИ органов брюшной полости "
        "от 30.11.2026: Второе заключение."
    )


def test_generate_groups_nonconsecutive_studies(app_context):
    source_text = (
        "ЭКГ (29.11.2026)\n"
        "Заключение: Первое заключение.\n\n"
        "УЗИ ОБП (30.11.2026)\n"
        "Заключение: Без патологии.\n\n"
        "ЭКГ (30.11.2026)\n"
        "Заключение: Второе заключение."
    )

    assert generate_instrumental_text(source_text) == (
        "По данным ЭКГ от 29.11.2026: Первое заключение.\n"
        "По данным ЭКГ от 30.11.2026: Второе заключение.\n\n"
        "По данным УЗИ ОБП от 30.11.2026: Без патологии."
    )


def test_generate_preserves_same_date_studies(app_context):
    source_text = (
        "ЭКГ (30.11.2026 08:00)\n"
        "Заключение: Первое заключение.\n\n"
        "ЭКГ (30.11.2026 16:00)\n"
        "Заключение: Второе заключение."
    )

    assert generate_instrumental_text(source_text) == (
        "По данным ЭКГ от 30.11.2026: Первое заключение.\n"
        "По данным ЭКГ от 30.11.2026: Второе заключение."
    )


def test_generate_skips_empty_study_between_valid_studies(
    app_context,
):
    source_text = (
        "ЭКГ (29.11.2026)\n"
        "Заключение: Первое заключение.\n\n"
        "УЗИ ОБП (30.11.2026)\n"
        "Заключение:\n\n"
        "ЭКГ (30.11.2026)\n"
        "Заключение: Второе заключение."
    )

    assert generate_instrumental_text(source_text) == (
        "По данным ЭКГ от 29.11.2026: Первое заключение.\n"
        "По данным ЭКГ от 30.11.2026: Второе заключение."
    )


def test_generate_ignores_text_before_first_header(app_context):
    source_text = (
        "Посторонний текст.\n"
        "Дополнительная информация.\n\n"
        "ЭКГ (30.11.2026)\n"
        "Заключение: Синусовый ритм."
    )

    assert generate_instrumental_text(source_text) == (
        "По данным ЭКГ от 30.11.2026: Синусовый ритм."
    )
