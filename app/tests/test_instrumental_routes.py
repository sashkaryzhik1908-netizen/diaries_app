from datetime import datetime

import pytest
from werkzeug.security import generate_password_hash

from app.extensions import db
from app.models import Diary, User
from instrumental import services as instrumental_service
from instrumental.models import (
    InstrumentalAlias,
    InstrumentalIndicator,
    InstrumentalSource,
)

BASE_URL = "/instrumental"
INDICATORS_URL = f"{BASE_URL}/indicators"
ALIASES_URL = f"{BASE_URL}/aliases"


@pytest.fixture
def app_context(app):
    with app.app_context():
        yield


@pytest.fixture
def admin(app_context):
    user = User(
        username="instrumental_admin",
        password=generate_password_hash("123456"),
        is_admin=True,
    )

    db.session.add(user)
    db.session.commit()

    return user


@pytest.fixture
def regular_user(app_context):
    user = User(
        username="instrumental_user",
        password=generate_password_hash("123456"),
        is_admin=False,
    )

    db.session.add(user)
    db.session.commit()

    return user


@pytest.fixture
def second_user(app_context):
    user = User(
        username="instrumental_second_user",
        password=generate_password_hash("123456"),
        is_admin=False,
    )

    db.session.add(user)
    db.session.commit()

    return user


def login_user(client, user):
    client.post(
        "/login",
        data={
            "username": user.username,
            "password": "123456",
        },
    )

    with client.session_transaction() as session:
        assert session["_user_id"] == str(user.id)

    return client


@pytest.fixture
def admin_client(client, admin):
    return login_user(client, admin)


@pytest.fixture
def user_client(client, regular_user):
    return login_user(client, regular_user)


@pytest.fixture
def indicator(app_context):
    return instrumental_service.create_instrumental_indicator(
        "УЗИ органов брюшной полости",
    )


@pytest.fixture
def second_indicator(app_context):
    return instrumental_service.create_instrumental_indicator(
        "Рентгенография ОГК",
    )


@pytest.fixture
def alias(indicator):
    return instrumental_service.create_instrumental_alias(
        indicator.id,
        "УЗИ ОБП",
    )


@pytest.fixture
def diary(regular_user):
    diary = Diary(
        user_id=regular_user.id,
        number=1,
        created_at=datetime(2026, 11, 30, 10, 0),
    )

    db.session.add(diary)
    db.session.commit()

    return diary


@pytest.fixture
def foreign_diary(second_user):
    diary = Diary(
        user_id=second_user.id,
        number=1,
        created_at=datetime(2026, 11, 30, 10, 0),
    )

    db.session.add(diary)
    db.session.commit()

    return diary


@pytest.fixture
def source(diary):
    return instrumental_service.save_instrumental_source(
        diary_id=diary.id,
        source=None,
        source_text="Первоначальный исходный текст",
        result_text="Первоначальный результат",
    )


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/indicators"),
        ("GET", "/indicators/add"),
        ("POST", "/indicators/add"),
        ("GET", "/indicators/edit/1"),
        ("POST", "/indicators/edit/1"),
        ("POST", "/indicators/delete/1"),
        ("GET", "/aliases/1"),
        ("GET", "/aliases/add/1"),
        ("POST", "/aliases/add/1"),
        ("GET", "/aliases/edit/1"),
        ("POST", "/aliases/edit/1"),
        ("POST", "/aliases/delete/1"),
        ("GET", "/diary/1"),
        ("POST", "/diary/1"),
    ],
)
def test_anonymous_access(client, method, path):
    response = client.open(
        f"{BASE_URL}{path}",
        method=method,
    )

    assert response.status_code == 302
    assert "/login" in response.location


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/indicators"),
        ("GET", "/indicators/add"),
        ("POST", "/indicators/add"),
        ("GET", "/indicators/edit/1"),
        ("POST", "/indicators/edit/1"),
        ("POST", "/indicators/delete/1"),
        ("GET", "/aliases/1"),
        ("GET", "/aliases/add/1"),
        ("POST", "/aliases/add/1"),
        ("GET", "/aliases/edit/1"),
        ("POST", "/aliases/edit/1"),
        ("POST", "/aliases/delete/1"),
    ],
)
def test_regular_user_cannot_manage_indicators(
    user_client,
    method,
    path,
):
    response = user_client.open(
        f"{BASE_URL}{path}",
        method=method,
    )

    assert response.status_code == 403


def test_list_indicators_empty(admin_client):
    response = admin_client.get(INDICATORS_URL)

    assert response.status_code == 200


def test_list_indicators(
    admin_client,
    indicator,
    second_indicator,
):
    response = admin_client.get(INDICATORS_URL)

    assert response.status_code == 200
    assert indicator.name.encode() in response.data
    assert second_indicator.name.encode() in response.data


def test_list_indicators_sorted(admin_client):
    instrumental_service.create_instrumental_indicator(
        "ZZZ Test method",
    )
    instrumental_service.create_instrumental_indicator(
        "AAA Test method",
    )

    response = admin_client.get(INDICATORS_URL)

    assert response.status_code == 200

    assert response.data.index(
        b"AAA Test method",
    ) < response.data.index(
        b"ZZZ Test method",
    )


def test_add_indicator_get(admin_client):
    response = admin_client.get(
        f"{INDICATORS_URL}/add",
    )

    assert response.status_code == 200
    assert b'name="name"' in response.data


def test_add_indicator_post(admin_client):
    response = admin_client.post(
        f"{INDICATORS_URL}/add",
        data={"name": "Эхокардиография"},
    )

    assert response.status_code == 302
    assert response.location.endswith(INDICATORS_URL)

    indicator = InstrumentalIndicator.query.filter_by(
        name="Эхокардиография",
    ).one()

    assert indicator.id is not None


def test_add_indicator_success_message(admin_client):
    response = admin_client.post(
        f"{INDICATORS_URL}/add",
        data={"name": "Эхокардиография"},
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert "Метод добавлен.".encode() in response.data


@pytest.mark.parametrize("name", ["", " ", "   "])
def test_add_indicator_invalid_name(admin_client, name):
    response = admin_client.post(
        f"{INDICATORS_URL}/add",
        data={"name": name},
    )

    assert response.status_code == 200
    assert InstrumentalIndicator.query.count() == 0


def test_add_indicator_missing_name(admin_client):
    response = admin_client.post(
        f"{INDICATORS_URL}/add",
        data={},
    )

    assert response.status_code == 200
    assert InstrumentalIndicator.query.count() == 0


def test_edit_indicator_get(admin_client, indicator):
    response = admin_client.get(
        f"{INDICATORS_URL}/edit/{indicator.id}",
    )

    assert response.status_code == 200
    assert indicator.name.encode() in response.data


def test_edit_indicator_post(admin_client, indicator):
    indicator_id = indicator.id

    response = admin_client.post(
        f"{INDICATORS_URL}/edit/{indicator_id}",
        data={"name": "УЗИ брюшной полости"},
    )

    assert response.status_code == 302
    assert response.location.endswith(INDICATORS_URL)

    db.session.expire_all()

    saved = db.session.get(
        InstrumentalIndicator,
        indicator_id,
    )

    assert saved.name == "УЗИ брюшной полости"


def test_edit_indicator_success_message(
    admin_client,
    indicator,
):
    response = admin_client.post(
        f"{INDICATORS_URL}/edit/{indicator.id}",
        data={"name": "Новое название"},
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert "Метод изменён.".encode() in response.data


@pytest.mark.parametrize("name", ["", " ", "   "])
def test_edit_indicator_invalid_name(
    admin_client,
    indicator,
    name,
):
    old_name = indicator.name

    response = admin_client.post(
        f"{INDICATORS_URL}/edit/{indicator.id}",
        data={"name": name},
    )

    assert response.status_code == 200

    db.session.refresh(indicator)

    assert indicator.name == old_name


@pytest.mark.parametrize("method", ["GET", "POST"])
def test_edit_nonexistent_indicator(admin_client, method):
    response = admin_client.open(
        f"{INDICATORS_URL}/edit/999999",
        method=method,
        data={"name": "Новое название"},
    )

    assert response.status_code == 404


def test_edit_indicator_preserves_alias(
    admin_client,
    indicator,
    alias,
):
    alias_id = alias.id

    response = admin_client.post(
        f"{INDICATORS_URL}/edit/{indicator.id}",
        data={"name": "Новое название"},
    )

    assert response.status_code == 302

    saved = db.session.get(InstrumentalAlias, alias_id)

    assert saved is not None
    assert saved.indicator_id == indicator.id
    assert saved.alias == "УЗИ ОБП"


def test_delete_indicator(admin_client, indicator):
    indicator_id = indicator.id

    response = admin_client.post(
        f"{INDICATORS_URL}/delete/{indicator_id}",
    )

    assert response.status_code == 302
    assert response.location.endswith(INDICATORS_URL)

    assert (
        db.session.get(
            InstrumentalIndicator,
            indicator_id,
        )
        is None
    )


def test_delete_indicator_success_message(
    admin_client,
    indicator,
):
    response = admin_client.post(
        f"{INDICATORS_URL}/delete/{indicator.id}",
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert "Метод удалён.".encode() in response.data


def test_delete_indicator_get_not_allowed(
    admin_client,
    indicator,
):
    indicator_id = indicator.id

    response = admin_client.get(
        f"{INDICATORS_URL}/delete/{indicator_id}",
    )

    assert response.status_code == 405

    assert (
        db.session.get(
            InstrumentalIndicator,
            indicator_id,
        )
        is not None
    )


def test_delete_nonexistent_indicator(admin_client):
    response = admin_client.post(
        f"{INDICATORS_URL}/delete/999999",
    )

    assert response.status_code == 404


def test_delete_indicator_preserves_other_indicators(
    admin_client,
    indicator,
    second_indicator,
):
    second_id = second_indicator.id

    response = admin_client.post(
        f"{INDICATORS_URL}/delete/{indicator.id}",
    )

    assert response.status_code == 302

    assert (
        db.session.get(
            InstrumentalIndicator,
            second_id,
        )
        is not None
    )


def test_list_aliases_empty(admin_client, indicator):
    response = admin_client.get(
        f"{ALIASES_URL}/{indicator.id}",
    )

    assert response.status_code == 200


def test_list_aliases(admin_client, indicator, alias):
    response = admin_client.get(
        f"{ALIASES_URL}/{indicator.id}",
    )

    assert response.status_code == 200
    assert alias.alias.encode() in response.data


def test_list_aliases_filters_by_indicator(
    admin_client,
    indicator,
    second_indicator,
    alias,
):
    foreign_alias = instrumental_service.create_instrumental_alias(
        second_indicator.id,
        "Другой уникальный алиас",
    )

    response = admin_client.get(
        f"{ALIASES_URL}/{indicator.id}",
    )

    assert response.status_code == 200
    assert alias.alias.encode() in response.data
    assert foreign_alias.alias.encode() not in response.data


def test_list_aliases_sorted(admin_client, indicator):
    for alias_text in ["CCC Alias", "AAA Alias", "BBB Alias"]:
        instrumental_service.create_instrumental_alias(
            indicator.id,
            alias_text,
        )

    response = admin_client.get(
        f"{ALIASES_URL}/{indicator.id}",
    )

    assert response.status_code == 200

    first = response.data.index(b"AAA Alias")
    second = response.data.index(b"BBB Alias")
    third = response.data.index(b"CCC Alias")

    assert first < second < third


def test_list_aliases_nonexistent_indicator(admin_client):
    response = admin_client.get(
        f"{ALIASES_URL}/999999",
    )

    assert response.status_code == 404


def test_add_alias_get(admin_client, indicator):
    response = admin_client.get(
        f"{ALIASES_URL}/add/{indicator.id}",
    )

    assert response.status_code == 200
    assert b'name="alias"' in response.data


def test_add_alias_post(admin_client, indicator):
    response = admin_client.post(
        f"{ALIASES_URL}/add/{indicator.id}",
        data={
            "indicator_id": indicator.id,
            "alias": "УЗИ ОБП",
        },
    )

    assert response.status_code == 302

    assert response.location.endswith(
        f"{ALIASES_URL}/{indicator.id}",
    )

    alias = InstrumentalAlias.query.filter_by(
        alias="УЗИ ОБП",
    ).one()

    assert alias.indicator_id == indicator.id


def test_add_alias_success_message(admin_client, indicator):
    response = admin_client.post(
        f"{ALIASES_URL}/add/{indicator.id}",
        data={
            "indicator_id": indicator.id,
            "alias": "УЗИ ОБП",
        },
        follow_redirects=True,
    )

    assert response.status_code == 200

    assert "Альтернативное название добавлено.".encode() in response.data


@pytest.mark.parametrize("alias_text", ["", " ", "   "])
def test_add_alias_invalid_text(
    admin_client,
    indicator,
    alias_text,
):
    response = admin_client.post(
        f"{ALIASES_URL}/add/{indicator.id}",
        data={
            "indicator_id": indicator.id,
            "alias": alias_text,
        },
    )

    assert response.status_code == 200
    assert InstrumentalAlias.query.count() == 0


def test_add_alias_invalid_indicator_choice(
    admin_client,
    indicator,
):
    response = admin_client.post(
        f"{ALIASES_URL}/add/{indicator.id}",
        data={
            "indicator_id": 999999,
            "alias": "УЗИ ОБП",
        },
    )

    assert response.status_code == 200
    assert InstrumentalAlias.query.count() == 0


@pytest.mark.parametrize("method", ["GET", "POST"])
def test_add_alias_nonexistent_indicator(
    admin_client,
    method,
):
    response = admin_client.open(
        f"{ALIASES_URL}/add/999999",
        method=method,
        data={
            "indicator_id": 999999,
            "alias": "УЗИ ОБП",
        },
    )

    assert response.status_code == 404


def test_edit_alias_get(admin_client, alias):
    response = admin_client.get(
        f"{ALIASES_URL}/edit/{alias.id}",
    )

    assert response.status_code == 200
    assert alias.alias.encode() in response.data


def test_edit_alias_post(admin_client, indicator, alias):
    alias_id = alias.id

    response = admin_client.post(
        f"{ALIASES_URL}/edit/{alias_id}",
        data={
            "indicator_id": indicator.id,
            "alias": "Ультразвуковое исследование ОБП",
        },
    )

    assert response.status_code == 302

    assert response.location.endswith(
        f"{ALIASES_URL}/{indicator.id}",
    )

    db.session.expire_all()

    saved = db.session.get(InstrumentalAlias, alias_id)

    assert saved.alias == "Ультразвуковое исследование ОБП"
    assert saved.indicator_id == indicator.id


def test_edit_alias_changes_indicator(
    admin_client,
    alias,
    second_indicator,
):
    alias_id = alias.id

    response = admin_client.post(
        f"{ALIASES_URL}/edit/{alias_id}",
        data={
            "indicator_id": second_indicator.id,
            "alias": "Рентген ОГК",
        },
    )

    assert response.status_code == 302

    assert response.location.endswith(
        f"{ALIASES_URL}/{second_indicator.id}",
    )

    db.session.expire_all()

    saved = db.session.get(InstrumentalAlias, alias_id)

    assert saved.indicator_id == second_indicator.id
    assert saved.alias == "Рентген ОГК"


def test_edit_alias_success_message(
    admin_client,
    indicator,
    alias,
):
    response = admin_client.post(
        f"{ALIASES_URL}/edit/{alias.id}",
        data={
            "indicator_id": indicator.id,
            "alias": "Новое название",
        },
        follow_redirects=True,
    )

    assert response.status_code == 200

    assert "Альтернативное название изменено.".encode() in response.data


@pytest.mark.parametrize("alias_text", ["", " ", "   "])
def test_edit_alias_invalid_text(
    admin_client,
    indicator,
    alias,
    alias_text,
):
    old_text = alias.alias

    response = admin_client.post(
        f"{ALIASES_URL}/edit/{alias.id}",
        data={
            "indicator_id": indicator.id,
            "alias": alias_text,
        },
    )

    assert response.status_code == 200

    db.session.refresh(alias)

    assert alias.alias == old_text


def test_edit_alias_invalid_indicator_choice(
    admin_client,
    alias,
):
    old_indicator_id = alias.indicator_id
    old_text = alias.alias

    response = admin_client.post(
        f"{ALIASES_URL}/edit/{alias.id}",
        data={
            "indicator_id": 999999,
            "alias": "Новое название",
        },
    )

    assert response.status_code == 200

    db.session.refresh(alias)

    assert alias.indicator_id == old_indicator_id
    assert alias.alias == old_text


@pytest.mark.parametrize("method", ["GET", "POST"])
def test_edit_nonexistent_alias(
    admin_client,
    indicator,
    method,
):
    response = admin_client.open(
        f"{ALIASES_URL}/edit/999999",
        method=method,
        data={
            "indicator_id": indicator.id,
            "alias": "Новое название",
        },
    )

    assert response.status_code == 404


def test_delete_alias(admin_client, indicator, alias):
    alias_id = alias.id

    response = admin_client.post(
        f"{ALIASES_URL}/delete/{alias_id}",
    )

    assert response.status_code == 302

    assert response.location.endswith(
        f"{ALIASES_URL}/{indicator.id}",
    )

    assert (
        db.session.get(
            InstrumentalAlias,
            alias_id,
        )
        is None
    )


def test_delete_alias_success_message(admin_client, alias):
    response = admin_client.post(
        f"{ALIASES_URL}/delete/{alias.id}",
        follow_redirects=True,
    )

    assert response.status_code == 200

    assert "Альтернативное название удалено.".encode() in response.data


def test_delete_alias_get_not_allowed(admin_client, alias):
    alias_id = alias.id

    response = admin_client.get(
        f"{ALIASES_URL}/delete/{alias_id}",
    )

    assert response.status_code == 405

    assert (
        db.session.get(
            InstrumentalAlias,
            alias_id,
        )
        is not None
    )


def test_delete_nonexistent_alias(admin_client):
    response = admin_client.post(
        f"{ALIASES_URL}/delete/999999",
    )

    assert response.status_code == 404


def test_delete_alias_preserves_indicator(
    admin_client,
    indicator,
    alias,
):
    indicator_id = indicator.id

    response = admin_client.post(
        f"{ALIASES_URL}/delete/{alias.id}",
    )

    assert response.status_code == 302

    assert (
        db.session.get(
            InstrumentalIndicator,
            indicator_id,
        )
        is not None
    )


def test_delete_alias_preserves_other_aliases(
    admin_client,
    indicator,
    alias,
):
    second_alias = instrumental_service.create_instrumental_alias(
        indicator.id,
        "Другой алиас",
    )

    second_id = second_alias.id

    response = admin_client.post(
        f"{ALIASES_URL}/delete/{alias.id}",
    )

    assert response.status_code == 302

    assert (
        db.session.get(
            InstrumentalAlias,
            second_id,
        )
        is not None
    )


def test_diary_instrumental_get(user_client, diary):
    response = user_client.get(
        f"{BASE_URL}/diary/{diary.id}",
    )

    assert response.status_code == 200
    assert b'name="source_text"' in response.data


def test_diary_instrumental_get_existing_source(
    user_client,
    diary,
    source,
):
    response = user_client.get(
        f"{BASE_URL}/diary/{diary.id}",
    )

    assert response.status_code == 200
    assert source.source_text.encode() in response.data


@pytest.mark.parametrize("method", ["GET", "POST"])
def test_diary_instrumental_nonexistent_diary(
    user_client,
    method,
):
    response = user_client.open(
        f"{BASE_URL}/diary/999999",
        method=method,
        data={"source_text": "Тестовый текст"},
    )

    assert response.status_code == 404


@pytest.mark.parametrize("method", ["GET", "POST"])
def test_diary_instrumental_foreign_diary(
    user_client,
    foreign_diary,
    method,
):
    response = user_client.open(
        f"{BASE_URL}/diary/{foreign_diary.id}",
        method=method,
        data={"source_text": "Посторонний текст"},
    )

    assert response.status_code == 404

    assert (
        InstrumentalSource.query.filter_by(
            diary_id=foreign_diary.id,
        ).count()
        == 0
    )


@pytest.mark.parametrize("method", ["GET", "POST"])
def test_admin_cannot_access_foreign_diary(
    admin_client,
    diary,
    method,
):
    response = admin_client.open(
        f"{BASE_URL}/diary/{diary.id}",
        method=method,
        data={"source_text": "Посторонний текст"},
    )

    assert response.status_code == 404


def test_diary_instrumental_create_source(
    user_client,
    diary,
):
    source_text = "ЭКГ (30.11.2026 10:00)\nЗаключение: Синусовый ритм."

    response = user_client.post(
        f"{BASE_URL}/diary/{diary.id}",
        data={"source_text": source_text},
    )

    assert response.status_code == 302

    saved = InstrumentalSource.query.filter_by(
        diary_id=diary.id,
    ).one()

    assert saved.source_text == source_text

    assert saved.result_text == ("По данным ЭКГ от 30.11.2026: Синусовый ритм.")


def test_diary_instrumental_update_source(
    user_client,
    diary,
    source,
):
    source_id = source.id

    source_text = "ЭКГ (01.12.2026)\nЗаключение: Синусовая тахикардия."

    response = user_client.post(
        f"{BASE_URL}/diary/{diary.id}",
        data={"source_text": source_text},
    )

    assert response.status_code == 302

    db.session.expire_all()

    saved = db.session.get(
        InstrumentalSource,
        source_id,
    )

    assert saved.source_text == source_text

    assert saved.result_text == ("По данным ЭКГ от 01.12.2026: Синусовая тахикардия.")

    assert (
        InstrumentalSource.query.filter_by(
            diary_id=diary.id,
        ).count()
        == 1
    )


def test_diary_instrumental_resolves_alias(
    user_client,
    diary,
    indicator,
    alias,
):
    source_text = "УЗИ ОБП (30.11.2026)\nЗаключение: Без патологии."

    response = user_client.post(
        f"{BASE_URL}/diary/{diary.id}",
        data={"source_text": source_text},
    )

    assert response.status_code == 302

    saved = InstrumentalSource.query.filter_by(
        diary_id=diary.id,
    ).one()

    assert saved.result_text == (
        f"По данным {indicator.name} от 30.11.2026: Без патологии."
    )


def test_diary_instrumental_without_valid_headers(
    user_client,
    diary,
):
    response = user_client.post(
        f"{BASE_URL}/diary/{diary.id}",
        data={"source_text": "Произвольный текст"},
    )

    assert response.status_code == 302

    saved = InstrumentalSource.query.filter_by(
        diary_id=diary.id,
    ).one()

    assert saved.source_text == "Произвольный текст"
    assert saved.result_text == ""


def test_diary_instrumental_success_message(
    user_client,
    diary,
):
    response = user_client.post(
        f"{BASE_URL}/diary/{diary.id}",
        data={
            "source_text": ("ЭКГ (30.11.2026)\nЗаключение: Синусовый ритм."),
        },
        follow_redirects=True,
    )

    assert response.status_code == 200

    assert "Текст исследований сохранён.".encode() in response.data


def test_diary_instrumental_redirects_to_diary(
    user_client,
    diary,
):
    from flask import url_for

    with user_client.application.test_request_context():
        expected_url = url_for(
            "diaries.view_diary",
            diary_id=diary.id,
        )

    response = user_client.post(
        f"{BASE_URL}/diary/{diary.id}",
        data={"source_text": "Тестовый текст"},
    )

    assert response.status_code == 302
    assert response.location.endswith(expected_url)


def test_foreign_diary_source_cannot_be_modified(
    user_client,
    foreign_diary,
):
    source = instrumental_service.save_instrumental_source(
        diary_id=foreign_diary.id,
        source=None,
        source_text="Исходный текст владельца",
        result_text="Результат владельца",
    )

    source_id = source.id

    response = user_client.post(
        f"{BASE_URL}/diary/{foreign_diary.id}",
        data={"source_text": "Попытка изменения"},
    )

    assert response.status_code == 404

    db.session.expire_all()

    saved = db.session.get(
        InstrumentalSource,
        source_id,
    )

    assert saved.source_text == "Исходный текст владельца"
    assert saved.result_text == "Результат владельца"


def test_diary_instrumental_save_error(
    user_client,
    diary,
    monkeypatch,
):
    def raise_error(*args, **kwargs):
        raise RuntimeError("Ошибка сохранения")

    monkeypatch.setattr(
        instrumental_service,
        "save_instrumental_source",
        raise_error,
    )

    response = user_client.post(
        f"{BASE_URL}/diary/{diary.id}",
        data={
            "source_text": ("ЭКГ (30.11.2026)\nЗаключение: Синусовый ритм."),
        },
    )

    assert response.status_code == 302

    with user_client.session_transaction() as session:
        assert (
            "danger",
            "Не удалось сохранить текст.",
        ) in session.get("_flashes", [])

    assert (
        InstrumentalSource.query.filter_by(
            diary_id=diary.id,
        ).count()
        == 0
    )


def test_diary_instrumental_rollback_new_source(
    user_client,
    diary,
    monkeypatch,
):
    def save_and_raise(
        diary_id,
        source,
        source_text,
        result_text,
    ):
        new_source = InstrumentalSource(
            diary_id=diary_id,
            source_text=source_text,
            result_text=result_text,
        )

        db.session.add(new_source)
        db.session.flush()

        raise RuntimeError("Ошибка после flush")

    monkeypatch.setattr(
        instrumental_service,
        "save_instrumental_source",
        save_and_raise,
    )

    response = user_client.post(
        f"{BASE_URL}/diary/{diary.id}",
        data={"source_text": "Новый текст"},
    )

    assert response.status_code == 302

    assert (
        InstrumentalSource.query.filter_by(
            diary_id=diary.id,
        ).count()
        == 0
    )


def test_diary_instrumental_rollback_existing_source(
    user_client,
    diary,
    source,
    monkeypatch,
):
    source_id = source.id
    old_source_text = source.source_text
    old_result_text = source.result_text

    def update_and_raise(
        diary_id,
        source,
        source_text,
        result_text,
    ):
        source.source_text = source_text
        source.result_text = result_text

        db.session.flush()

        raise RuntimeError("Ошибка обновления")

    monkeypatch.setattr(
        instrumental_service,
        "save_instrumental_source",
        update_and_raise,
    )

    response = user_client.post(
        f"{BASE_URL}/diary/{diary.id}",
        data={"source_text": "Изменённый текст"},
    )

    assert response.status_code == 302

    db.session.expire_all()

    saved = db.session.get(
        InstrumentalSource,
        source_id,
    )

    assert saved.source_text == old_source_text
    assert saved.result_text == old_result_text
