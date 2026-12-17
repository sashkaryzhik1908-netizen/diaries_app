from unittest.mock import Mock

import pytest
from werkzeug.security import generate_password_hash

from app.extensions import db
from app.models import Diary, User
from laboratory import routes as laboratory_routes
from laboratory import services as laboratory_service
from laboratory.models import (
    LaboratoryAlias,
    LaboratoryCategory,
    LaboratoryIndicator,
    LaboratorySource,
)

BASE_URL = "/laboratory"


@pytest.fixture
def app_context(app):
    with app.app_context():
        yield


@pytest.fixture
def admin(app_context):
    user = User(
        username="laboratory_admin",
        password=generate_password_hash("123456"),
        is_admin=True,
        is_superuser=True,
    )

    db.session.add(user)
    db.session.commit()

    return user


@pytest.fixture
def user(app_context):
    user = User(
        username="laboratory_user",
        password=generate_password_hash("123456"),
        is_admin=False,
        is_superuser=False,
    )

    db.session.add(user)
    db.session.commit()

    return user


@pytest.fixture
def second_user(app_context):
    user = User(
        username="second_laboratory_user",
        password=generate_password_hash("123456"),
        is_admin=False,
        is_superuser=False,
    )

    db.session.add(user)
    db.session.commit()

    return user


def login(client, user):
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
def admin_client(client, admin):
    return login(client, admin)


@pytest.fixture
def auth_client(client, user):
    return login(client, user)


@pytest.fixture
def category(app_context):
    return laboratory_service.create_laboratory_category(
        name="Общий анализ крови",
        slug="cbc",
    )


@pytest.fixture
def second_category(app_context):
    return laboratory_service.create_laboratory_category(
        name="Биохимический анализ крови",
        slug="biochemistry",
    )


@pytest.fixture
def indicator(category):
    return laboratory_service.create_laboratory_indicator(
        category_id=category.id,
        name="Гемоглобин",
        code="HGB",
        unit="г/л",
        precision=0,
    )


@pytest.fixture
def second_indicator(second_category):
    return laboratory_service.create_laboratory_indicator(
        category_id=second_category.id,
        name="Креатинин",
        code="CREA",
        unit="мкмоль/л",
        precision=1,
    )


@pytest.fixture
def alias(indicator):
    return laboratory_service.create_laboratory_alias(
        indicator.id,
        "Hemoglobin",
    )


@pytest.fixture
def diary(user):
    diary = Diary(
        user_id=user.id,
        number=1,
    )

    db.session.add(diary)
    db.session.commit()

    return diary


@pytest.fixture
def foreign_diary(second_user):
    diary = Diary(
        user_id=second_user.id,
        number=1,
    )

    db.session.add(diary)
    db.session.commit()

    return diary


@pytest.fixture
def laboratory_source(diary):
    return laboratory_service.save_laboratory_source(
        diary_id=diary.id,
        source=None,
        source_text="Исходный лабораторный текст",
        result_text="Обработанный лабораторный текст",
        ai_conclusion="Заключение ИИ",
    )


def assert_redirect(response, location):
    assert response.status_code == 302
    assert response.headers["Location"] == location


def get_indicator_form_data(category_id, **kwargs):
    data = {
        "category_id": category_id,
        "name": "Гемоглобин",
        "code": "HGB",
        "unit": "г/л",
        "precision": "0",
    }

    data.update(kwargs)

    return data


ADMIN_GET_URLS = [
    "/categories",
    "/categories/1",
    "/categories/add",
    "/categories/edit/1",
    "/indicators/add/1",
    "/indicators/edit/1",
    "/aliases/1",
    "/aliases/add/1",
    "/aliases/edit/1",
]

ADMIN_POST_URLS = [
    "/categories/add",
    "/categories/edit/1",
    "/categories/delete/1",
    "/indicators/add/1",
    "/indicators/edit/1",
    "/indicators/delete/1",
    "/aliases/add/1",
    "/aliases/edit/1",
    "/aliases/delete/1",
]


@pytest.mark.parametrize("url", ADMIN_GET_URLS)
def test_guest_cannot_get_admin_pages(client, url):
    response = client.get(f"{BASE_URL}{url}")

    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


@pytest.mark.parametrize("url", ADMIN_POST_URLS)
def test_guest_cannot_post_admin_pages(client, url):
    response = client.post(f"{BASE_URL}{url}")

    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


@pytest.mark.parametrize("url", ADMIN_GET_URLS)
def test_regular_user_cannot_get_admin_pages(
    auth_client,
    url,
):
    response = auth_client.get(f"{BASE_URL}{url}")

    assert response.status_code == 403


@pytest.mark.parametrize("url", ADMIN_POST_URLS)
def test_regular_user_cannot_post_admin_pages(
    auth_client,
    url,
):
    response = auth_client.post(f"{BASE_URL}{url}")

    assert response.status_code == 403


@pytest.mark.parametrize(
    ("method", "url"),
    [
        ("GET", "/diary/1"),
        ("POST", "/diary/1"),
        ("POST", "/diary/1/analyze"),
    ],
)
def test_guest_cannot_access_diary_laboratory(
    client,
    method,
    url,
):
    response = client.open(
        f"{BASE_URL}{url}",
        method=method,
    )

    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


@pytest.mark.parametrize(
    "url",
    [
        "/categories/delete/1",
        "/indicators/delete/1",
        "/aliases/delete/1",
        "/diary/1/analyze",
    ],
)
def test_post_only_routes_reject_get(admin_client, url):
    response = admin_client.get(f"{BASE_URL}{url}")

    assert response.status_code == 405


def test_list_categories_empty(admin_client):
    response = admin_client.get(
        f"{BASE_URL}/categories",
    )

    assert response.status_code == 200


def test_list_categories(
    admin_client,
    category,
    second_category,
):
    response = admin_client.get(
        f"{BASE_URL}/categories",
    )

    assert response.status_code == 200
    assert category.name.encode() in response.data
    assert second_category.name.encode() in response.data


def test_view_category(admin_client, category, indicator):
    response = admin_client.get(
        f"{BASE_URL}/categories/{category.id}",
    )

    assert response.status_code == 200
    assert category.name.encode() in response.data
    assert indicator.name.encode() in response.data


def test_view_category_filters_indicators(
    admin_client,
    category,
    indicator,
    second_indicator,
):
    response = admin_client.get(
        f"{BASE_URL}/categories/{category.id}",
    )

    assert response.status_code == 200
    assert indicator.name.encode() in response.data
    assert second_indicator.name.encode() not in response.data


def test_view_nonexistent_category(admin_client):
    response = admin_client.get(
        f"{BASE_URL}/categories/999999",
    )

    assert response.status_code == 404


def test_add_category_get(admin_client):
    response = admin_client.get(
        f"{BASE_URL}/categories/add",
    )

    assert response.status_code == 200


def test_add_category_post(admin_client):
    response = admin_client.post(
        f"{BASE_URL}/categories/add",
        data={
            "name": "Коагулограмма",
            "slug": "coagulogram",
        },
    )

    category = LaboratoryCategory.query.filter_by(
        slug="coagulogram",
    ).one()

    assert category.name == "Коагулограмма"

    assert_redirect(
        response,
        f"{BASE_URL}/categories/{category.id}",
    )


@pytest.mark.parametrize(
    "data",
    [
        {},
        {"name": "", "slug": "cbc"},
        {"name": "Общий анализ крови", "slug": ""},
        {"name": "", "slug": ""},
    ],
)
def test_add_category_invalid_form(admin_client, data):
    response = admin_client.post(
        f"{BASE_URL}/categories/add",
        data=data,
    )

    assert response.status_code == 200
    assert LaboratoryCategory.query.count() == 0


def test_edit_category_get(admin_client, category):
    response = admin_client.get(
        f"{BASE_URL}/categories/edit/{category.id}",
    )

    assert response.status_code == 200
    assert category.name.encode() in response.data


def test_edit_category_post(admin_client, category):
    category_id = category.id

    response = admin_client.post(
        f"{BASE_URL}/categories/edit/{category_id}",
        data={
            "name": "Новое название",
            "slug": "new_category",
        },
    )

    assert_redirect(
        response,
        f"{BASE_URL}/categories/{category_id}",
    )

    db.session.refresh(category)

    assert category.name == "Новое название"
    assert category.slug == "new_category"


def test_edit_category_invalid_form(
    admin_client,
    category,
):
    original_name = category.name
    original_slug = category.slug

    response = admin_client.post(
        f"{BASE_URL}/categories/edit/{category.id}",
        data={
            "name": "",
            "slug": "",
        },
    )

    assert response.status_code == 200

    db.session.refresh(category)

    assert category.name == original_name
    assert category.slug == original_slug


@pytest.mark.parametrize("method", ["GET", "POST"])
def test_edit_nonexistent_category(admin_client, method):
    response = admin_client.open(
        f"{BASE_URL}/categories/edit/999999",
        method=method,
    )

    assert response.status_code == 404


def test_delete_category(admin_client, category):
    category_id = category.id

    response = admin_client.post(
        f"{BASE_URL}/categories/delete/{category_id}",
    )

    assert_redirect(
        response,
        f"{BASE_URL}/categories",
    )

    assert (
        db.session.get(
            LaboratoryCategory,
            category_id,
        )
        is None
    )


def test_delete_nonexistent_category(admin_client):
    response = admin_client.post(
        f"{BASE_URL}/categories/delete/999999",
    )

    assert response.status_code == 404


def test_add_indicator_get(admin_client, category):
    response = admin_client.get(
        f"{BASE_URL}/indicators/add/{category.id}",
    )

    assert response.status_code == 200
    assert category.name.encode() in response.data


def test_add_indicator_post(admin_client, category):
    response = admin_client.post(
        f"{BASE_URL}/indicators/add/{category.id}",
        data=get_indicator_form_data(category.id),
    )

    assert_redirect(
        response,
        f"{BASE_URL}/categories/{category.id}",
    )

    indicator = LaboratoryIndicator.query.one()

    assert indicator.category_id == category.id
    assert indicator.name == "Гемоглобин"
    assert indicator.code == "HGB"
    assert indicator.unit == "г/л"
    assert indicator.precision == 0


def test_add_indicator_optional_fields(
    admin_client,
    category,
):
    response = admin_client.post(
        f"{BASE_URL}/indicators/add/{category.id}",
        data=get_indicator_form_data(
            category.id,
            code="",
            unit="",
            precision="",
        ),
    )

    assert_redirect(
        response,
        f"{BASE_URL}/categories/{category.id}",
    )

    indicator = LaboratoryIndicator.query.one()

    assert indicator.code is None
    assert indicator.unit is None
    assert indicator.precision is None


@pytest.mark.parametrize(
    "invalid_data",
    [
        {"name": ""},
        {"category_id": ""},
        {"category_id": "999999"},
        {"precision": "abc"},
        {"precision": "-1"},
    ],
)
def test_add_indicator_invalid_form(
    admin_client,
    category,
    invalid_data,
):
    data = get_indicator_form_data(category.id)
    data.update(invalid_data)

    response = admin_client.post(
        f"{BASE_URL}/indicators/add/{category.id}",
        data=data,
    )

    assert response.status_code == 200
    assert LaboratoryIndicator.query.count() == 0


@pytest.mark.parametrize("method", ["GET", "POST"])
def test_add_indicator_nonexistent_category(
    admin_client,
    method,
):
    response = admin_client.open(
        f"{BASE_URL}/indicators/add/999999",
        method=method,
    )

    assert response.status_code == 404


def test_edit_indicator_get(admin_client, indicator):
    response = admin_client.get(
        f"{BASE_URL}/indicators/edit/{indicator.id}",
    )

    assert response.status_code == 200
    assert indicator.name.encode() in response.data


def test_edit_indicator_post(admin_client, indicator):
    response = admin_client.post(
        f"{BASE_URL}/indicators/edit/{indicator.id}",
        data=get_indicator_form_data(
            indicator.category_id,
            name="Гемоглобин изменённый",
            code="HGB_NEW",
            unit="г/дл",
            precision="2",
        ),
    )

    assert_redirect(
        response,
        f"{BASE_URL}/categories/{indicator.category_id}",
    )

    db.session.refresh(indicator)

    assert indicator.name == "Гемоглобин изменённый"
    assert indicator.code == "HGB_NEW"
    assert indicator.unit == "г/дл"
    assert indicator.precision == 2


def test_edit_indicator_changes_category(
    admin_client,
    indicator,
    second_category,
):
    response = admin_client.post(
        f"{BASE_URL}/indicators/edit/{indicator.id}",
        data=get_indicator_form_data(
            second_category.id,
        ),
    )

    assert_redirect(
        response,
        f"{BASE_URL}/categories/{second_category.id}",
    )

    db.session.refresh(indicator)

    assert indicator.category_id == second_category.id


def test_edit_indicator_clears_optional_fields(
    admin_client,
    indicator,
):
    response = admin_client.post(
        f"{BASE_URL}/indicators/edit/{indicator.id}",
        data=get_indicator_form_data(
            indicator.category_id,
            code="",
            unit="",
            precision="",
        ),
    )

    assert_redirect(
        response,
        f"{BASE_URL}/categories/{indicator.category_id}",
    )

    db.session.refresh(indicator)

    assert indicator.code is None
    assert indicator.unit is None
    assert indicator.precision is None


def test_edit_indicator_invalid_form(
    admin_client,
    indicator,
):
    original_name = indicator.name

    response = admin_client.post(
        f"{BASE_URL}/indicators/edit/{indicator.id}",
        data=get_indicator_form_data(
            indicator.category_id,
            name="",
        ),
    )

    assert response.status_code == 200

    db.session.refresh(indicator)

    assert indicator.name == original_name


def test_edit_indicator_invalid_category(
    admin_client,
    indicator,
):
    original_category_id = indicator.category_id

    response = admin_client.post(
        f"{BASE_URL}/indicators/edit/{indicator.id}",
        data=get_indicator_form_data(999999),
    )

    assert response.status_code == 200

    db.session.refresh(indicator)

    assert indicator.category_id == original_category_id


@pytest.mark.parametrize("method", ["GET", "POST"])
def test_edit_nonexistent_indicator(
    admin_client,
    method,
):
    response = admin_client.open(
        f"{BASE_URL}/indicators/edit/999999",
        method=method,
    )

    assert response.status_code == 404


def test_delete_indicator(admin_client, indicator):
    indicator_id = indicator.id
    category_id = indicator.category_id

    response = admin_client.post(
        f"{BASE_URL}/indicators/delete/{indicator_id}",
    )

    assert_redirect(
        response,
        f"{BASE_URL}/categories/{category_id}",
    )

    assert (
        db.session.get(
            LaboratoryIndicator,
            indicator_id,
        )
        is None
    )

    assert (
        db.session.get(
            LaboratoryCategory,
            category_id,
        )
        is not None
    )


def test_delete_nonexistent_indicator(admin_client):
    response = admin_client.post(
        f"{BASE_URL}/indicators/delete/999999",
    )

    assert response.status_code == 404


def test_list_aliases_empty(admin_client, indicator):
    response = admin_client.get(
        f"{BASE_URL}/aliases/{indicator.id}",
    )

    assert response.status_code == 200


def test_list_aliases(admin_client, indicator, alias):
    response = admin_client.get(
        f"{BASE_URL}/aliases/{indicator.id}",
    )

    assert response.status_code == 200
    assert alias.alias.encode() in response.data


def test_list_aliases_filters_by_indicator(
    admin_client,
    indicator,
    alias,
    second_indicator,
):
    second_alias = laboratory_service.create_laboratory_alias(
        second_indicator.id,
        "Creatinine",
    )

    response = admin_client.get(
        f"{BASE_URL}/aliases/{indicator.id}",
    )

    assert response.status_code == 200
    assert alias.alias.encode() in response.data
    assert second_alias.alias.encode() not in response.data


def test_list_aliases_nonexistent_indicator(admin_client):
    response = admin_client.get(
        f"{BASE_URL}/aliases/999999",
    )

    assert response.status_code == 404


def test_add_alias_get(admin_client, indicator):
    response = admin_client.get(
        f"{BASE_URL}/aliases/add/{indicator.id}",
    )

    assert response.status_code == 200


def test_add_alias_post(admin_client, indicator):
    response = admin_client.post(
        f"{BASE_URL}/aliases/add/{indicator.id}",
        data={
            "indicator_id": indicator.id,
            "alias": "Hemoglobin",
        },
    )

    assert_redirect(
        response,
        f"{BASE_URL}/aliases/{indicator.id}",
    )

    alias = LaboratoryAlias.query.one()

    assert alias.alias == "Hemoglobin"
    assert alias.indicator_id == indicator.id


def test_add_alias_uses_indicator_from_url(
    admin_client,
    indicator,
    second_indicator,
):
    response = admin_client.post(
        f"{BASE_URL}/aliases/add/{indicator.id}",
        data={
            "indicator_id": second_indicator.id,
            "alias": "Test alias",
        },
    )

    assert_redirect(
        response,
        f"{BASE_URL}/aliases/{indicator.id}",
    )

    alias = LaboratoryAlias.query.one()

    assert alias.indicator_id == indicator.id


@pytest.mark.parametrize(
    "invalid_data",
    [
        {"alias": ""},
        {"indicator_id": ""},
        {"indicator_id": "999999"},
    ],
)
def test_add_alias_invalid_form(
    admin_client,
    indicator,
    invalid_data,
):
    data = {
        "indicator_id": indicator.id,
        "alias": "Hemoglobin",
    }

    data.update(invalid_data)

    response = admin_client.post(
        f"{BASE_URL}/aliases/add/{indicator.id}",
        data=data,
    )

    assert response.status_code == 200
    assert LaboratoryAlias.query.count() == 0


@pytest.mark.parametrize("method", ["GET", "POST"])
def test_add_alias_nonexistent_indicator(
    admin_client,
    method,
):
    response = admin_client.open(
        f"{BASE_URL}/aliases/add/999999",
        method=method,
    )

    assert response.status_code == 404


def test_edit_alias_get(admin_client, alias):
    response = admin_client.get(
        f"{BASE_URL}/aliases/edit/{alias.id}",
    )

    assert response.status_code == 200
    assert alias.alias.encode() in response.data


def test_edit_alias_post(admin_client, alias):
    indicator_id = alias.indicator_id

    response = admin_client.post(
        f"{BASE_URL}/aliases/edit/{alias.id}",
        data={
            "indicator_id": indicator_id,
            "alias": "New Hemoglobin",
        },
    )

    assert_redirect(
        response,
        f"{BASE_URL}/aliases/{indicator_id}",
    )

    db.session.refresh(alias)

    assert alias.alias == "New Hemoglobin"
    assert alias.indicator_id == indicator_id


def test_edit_alias_changes_indicator(
    admin_client,
    alias,
    second_indicator,
):
    response = admin_client.post(
        f"{BASE_URL}/aliases/edit/{alias.id}",
        data={
            "indicator_id": second_indicator.id,
            "alias": "Creatinine",
        },
    )

    assert_redirect(
        response,
        f"{BASE_URL}/aliases/{second_indicator.id}",
    )

    db.session.refresh(alias)

    assert alias.indicator_id == second_indicator.id
    assert alias.alias == "Creatinine"


def test_edit_alias_invalid_form(admin_client, alias):
    original_alias = alias.alias

    response = admin_client.post(
        f"{BASE_URL}/aliases/edit/{alias.id}",
        data={
            "indicator_id": alias.indicator_id,
            "alias": "",
        },
    )

    assert response.status_code == 200

    db.session.refresh(alias)

    assert alias.alias == original_alias


def test_edit_alias_invalid_indicator(admin_client, alias):
    original_indicator_id = alias.indicator_id

    response = admin_client.post(
        f"{BASE_URL}/aliases/edit/{alias.id}",
        data={
            "indicator_id": 999999,
            "alias": "New alias",
        },
    )

    assert response.status_code == 200

    db.session.refresh(alias)

    assert alias.indicator_id == original_indicator_id


@pytest.mark.parametrize("method", ["GET", "POST"])
def test_edit_nonexistent_alias(admin_client, method):
    response = admin_client.open(
        f"{BASE_URL}/aliases/edit/999999",
        method=method,
    )

    assert response.status_code == 404


def test_delete_alias(admin_client, alias):
    alias_id = alias.id
    indicator_id = alias.indicator_id

    response = admin_client.post(
        f"{BASE_URL}/aliases/delete/{alias_id}",
    )

    assert_redirect(
        response,
        f"{BASE_URL}/aliases/{indicator_id}",
    )

    assert (
        db.session.get(
            LaboratoryAlias,
            alias_id,
        )
        is None
    )

    assert (
        db.session.get(
            LaboratoryIndicator,
            indicator_id,
        )
        is not None
    )


def test_delete_nonexistent_alias(admin_client):
    response = admin_client.post(
        f"{BASE_URL}/aliases/delete/999999",
    )

    assert response.status_code == 404


def test_diary_laboratory_get(auth_client, diary):
    response = auth_client.get(
        f"{BASE_URL}/diary/{diary.id}",
    )

    assert response.status_code == 200


def test_diary_laboratory_get_existing_source(
    auth_client,
    diary,
    laboratory_source,
):
    response = auth_client.get(
        f"{BASE_URL}/diary/{diary.id}",
    )

    assert response.status_code == 200

    assert laboratory_source.source_text.encode() in (response.data)


@pytest.mark.parametrize("method", ["GET", "POST"])
def test_diary_laboratory_nonexistent(
    auth_client,
    method,
):
    response = auth_client.open(
        f"{BASE_URL}/diary/999999",
        method=method,
    )

    assert response.status_code == 404


@pytest.mark.parametrize("method", ["GET", "POST"])
def test_diary_laboratory_foreign_diary(
    auth_client,
    foreign_diary,
    method,
):
    response = auth_client.open(
        f"{BASE_URL}/diary/{foreign_diary.id}",
        method=method,
        data={
            "source_text": "Попытка изменить чужой дневник",
            "ai_conclusion": "",
        },
    )

    assert response.status_code == 404

    assert (
        LaboratorySource.query.filter_by(
            diary_id=foreign_diary.id,
        ).count()
        == 0
    )


def test_diary_laboratory_create(
    auth_client,
    diary,
    monkeypatch,
):
    generator = Mock(
        return_value="Обработанный текст",
    )

    monkeypatch.setattr(
        laboratory_service,
        "generate_laboratory_text",
        generator,
    )

    response = auth_client.post(
        f"{BASE_URL}/diary/{diary.id}",
        data={
            "source_text": "Исходный текст",
            "ai_conclusion": "Заключение ИИ",
        },
    )

    assert response.status_code == 302

    source = LaboratorySource.query.filter_by(
        diary_id=diary.id,
    ).one()

    assert source.source_text == "Исходный текст"
    assert source.result_text == "Обработанный текст"
    assert source.ai_conclusion == "Заключение ИИ"

    generator.assert_called_once_with("Исходный текст")


def test_diary_laboratory_update(
    auth_client,
    diary,
    laboratory_source,
    monkeypatch,
):
    source_id = laboratory_source.id

    monkeypatch.setattr(
        laboratory_service,
        "generate_laboratory_text",
        lambda text: "Новый результат",
    )

    response = auth_client.post(
        f"{BASE_URL}/diary/{diary.id}",
        data={
            "source_text": "Новый исходный текст",
            "ai_conclusion": "Новое заключение",
        },
    )

    assert response.status_code == 302

    db.session.refresh(laboratory_source)

    assert laboratory_source.id == source_id
    assert laboratory_source.source_text == ("Новый исходный текст")
    assert laboratory_source.result_text == "Новый результат"
    assert laboratory_source.ai_conclusion == "Новое заключение"

    assert (
        LaboratorySource.query.filter_by(
            diary_id=diary.id,
        ).count()
        == 1
    )


@pytest.mark.parametrize(
    ("conclusion", "expected"),
    [
        ("", ""),
        ("   ", ""),
        ("  Заключение ИИ  ", "Заключение ИИ"),
        ("\nЗаключение ИИ\n", "Заключение ИИ"),
    ],
)
def test_diary_laboratory_strips_ai_conclusion(
    auth_client,
    diary,
    monkeypatch,
    conclusion,
    expected,
):
    monkeypatch.setattr(
        laboratory_service,
        "generate_laboratory_text",
        lambda text: "Результат",
    )

    response = auth_client.post(
        f"{BASE_URL}/diary/{diary.id}",
        data={
            "source_text": "Исходный текст",
            "ai_conclusion": conclusion,
        },
    )

    assert response.status_code == 302

    source = LaboratorySource.query.filter_by(
        diary_id=diary.id,
    ).one()

    assert source.ai_conclusion == expected


def test_diary_laboratory_without_ai_field(
    auth_client,
    diary,
    monkeypatch,
):
    monkeypatch.setattr(
        laboratory_service,
        "generate_laboratory_text",
        lambda text: "Результат",
    )

    response = auth_client.post(
        f"{BASE_URL}/diary/{diary.id}",
        data={
            "source_text": "Исходный текст",
        },
    )

    assert response.status_code == 302

    source = LaboratorySource.query.filter_by(
        diary_id=diary.id,
    ).one()

    assert source.ai_conclusion == ""


def test_diary_laboratory_real_parser(
    auth_client,
    diary,
    indicator,
):
    source_text = "Дата завершения заказа: 30.11.2026 10:00\nГемоглобин - 120 г/л;"

    response = auth_client.post(
        f"{BASE_URL}/diary/{diary.id}",
        data={
            "source_text": source_text,
            "ai_conclusion": "",
        },
    )

    assert response.status_code == 302

    source = LaboratorySource.query.filter_by(
        diary_id=diary.id,
    ).one()

    assert source.source_text == source_text
    assert "120" in source.result_text
    assert "Гемоглобин" in source.result_text


def test_diary_laboratory_generation_error(
    auth_client,
    diary,
    monkeypatch,
):
    generator = Mock(
        side_effect=ValueError("Ошибка парсера"),
    )

    monkeypatch.setattr(
        laboratory_service,
        "generate_laboratory_text",
        generator,
    )

    response = auth_client.post(
        f"{BASE_URL}/diary/{diary.id}",
        data={
            "source_text": "Некорректный текст",
            "ai_conclusion": "",
        },
    )

    assert response.status_code == 200

    assert (
        LaboratorySource.query.filter_by(
            diary_id=diary.id,
        ).count()
        == 0
    )


def test_diary_laboratory_save_error(
    auth_client,
    diary,
    monkeypatch,
):
    monkeypatch.setattr(
        laboratory_service,
        "generate_laboratory_text",
        lambda text: "Результат",
    )

    monkeypatch.setattr(
        laboratory_service,
        "save_laboratory_source",
        Mock(side_effect=RuntimeError("Ошибка сохранения")),
    )

    response = auth_client.post(
        f"{BASE_URL}/diary/{diary.id}",
        data={
            "source_text": "Исходный текст",
            "ai_conclusion": "",
        },
    )

    assert response.status_code == 200
    assert LaboratorySource.query.count() == 0


def test_diary_laboratory_rollback(
    auth_client,
    diary,
    laboratory_source,
    monkeypatch,
):
    original_text = laboratory_source.source_text
    original_result = laboratory_source.result_text
    original_conclusion = laboratory_source.ai_conclusion

    def failed_save(**kwargs):
        source = kwargs["source"]

        source.source_text = "Изменённый текст"
        source.result_text = "Изменённый результат"
        source.ai_conclusion = "Изменённое заключение"

        db.session.flush()

        raise RuntimeError("Ошибка транзакции")

    monkeypatch.setattr(
        laboratory_service,
        "generate_laboratory_text",
        lambda text: "Результат",
    )

    monkeypatch.setattr(
        laboratory_service,
        "save_laboratory_source",
        failed_save,
    )

    response = auth_client.post(
        f"{BASE_URL}/diary/{diary.id}",
        data={
            "source_text": "Новый текст",
            "ai_conclusion": "Новое заключение",
        },
    )

    assert response.status_code == 200

    db.session.refresh(laboratory_source)

    assert laboratory_source.source_text == original_text
    assert laboratory_source.result_text == original_result
    assert laboratory_source.ai_conclusion == original_conclusion


@pytest.mark.parametrize(
    "payload",
    [
        [],
        [1, 2],
        "Строка",
        123,
        True,
    ],
)
def test_analyze_invalid_json_type(
    auth_client,
    diary,
    payload,
):
    response = auth_client.post(
        f"{BASE_URL}/diary/{diary.id}/analyze",
        json=payload,
    )

    assert response.status_code == 400

    assert response.get_json() == {
        "error": "Некорректный запрос.",
    }


def test_analyze_without_json(auth_client, diary):
    response = auth_client.post(
        f"{BASE_URL}/diary/{diary.id}/analyze",
        data={
            "source_text": "Исследования",
        },
    )

    assert response.status_code == 400

    assert response.get_json() == {
        "error": "Некорректный запрос.",
    }


def test_analyze_malformed_json(auth_client, diary):
    response = auth_client.post(
        f"{BASE_URL}/diary/{diary.id}/analyze",
        data='{"source_text":',
        content_type="application/json",
    )

    assert response.status_code == 400

    assert response.get_json() == {
        "error": "Некорректный запрос.",
    }


def test_analyze_json_null(auth_client, diary):
    response = auth_client.post(
        f"{BASE_URL}/diary/{diary.id}/analyze",
        data="null",
        content_type="application/json",
    )

    assert response.status_code == 400

    assert response.get_json() == {
        "error": "Некорректный запрос.",
    }


@pytest.mark.parametrize(
    "source_text",
    [
        "",
        " ",
        "\n",
        "\t",
        None,
        123,
        False,
        [],
        {},
    ],
)
def test_analyze_invalid_source_text(
    auth_client,
    diary,
    source_text,
):
    response = auth_client.post(
        f"{BASE_URL}/diary/{diary.id}/analyze",
        json={
            "source_text": source_text,
        },
    )

    assert response.status_code == 400

    assert response.get_json() == {
        "error": "Введите лабораторные исследования.",
    }


def test_analyze_missing_source_text(auth_client, diary):
    response = auth_client.post(
        f"{BASE_URL}/diary/{diary.id}/analyze",
        json={},
    )

    assert response.status_code == 400

    assert response.get_json() == {
        "error": "Введите лабораторные исследования.",
    }


def test_analyze_nonexistent_diary(auth_client):
    response = auth_client.post(
        f"{BASE_URL}/diary/999999/analyze",
        json={
            "source_text": "Исследования",
        },
    )

    assert response.status_code == 404


def test_analyze_foreign_diary(
    auth_client,
    foreign_diary,
    monkeypatch,
):
    analyzer = Mock()

    monkeypatch.setattr(
        laboratory_routes,
        "analyze_laboratory_sections",
        analyzer,
    )

    response = auth_client.post(
        f"{BASE_URL}/diary/{foreign_diary.id}/analyze",
        json={
            "source_text": "Исследования",
        },
    )

    assert response.status_code == 404

    analyzer.assert_not_called()


def test_admin_cannot_analyze_foreign_diary(
    admin_client,
    diary,
    monkeypatch,
):
    analyzer = Mock()

    monkeypatch.setattr(
        laboratory_routes,
        "analyze_laboratory_sections",
        analyzer,
    )

    response = admin_client.post(
        f"{BASE_URL}/diary/{diary.id}/analyze",
        json={
            "source_text": "Исследования",
        },
    )

    assert response.status_code == 404

    analyzer.assert_not_called()


def test_analyze_success(
    auth_client,
    diary,
    monkeypatch,
):
    sections = {
        "ОАК": "Гемоглобин — 120 г/л",
    }

    generator = Mock(return_value=sections)

    analyzer = Mock(
        return_value="Заключение по анализу крови.",
    )

    monkeypatch.setattr(
        laboratory_service,
        "generate_laboratory_ai_sections",
        generator,
    )

    monkeypatch.setattr(
        laboratory_routes,
        "analyze_laboratory_sections",
        analyzer,
    )

    response = auth_client.post(
        f"{BASE_URL}/diary/{diary.id}/analyze",
        json={
            "source_text": "Исходный текст",
        },
    )

    assert response.status_code == 200

    assert response.get_json() == {
        "success": True,
        "conclusion": "Заключение по анализу крови.",
    }

    generator.assert_called_once_with("Исходный текст")
    analyzer.assert_called_once_with(sections)


def test_analyze_multiple_sections(
    auth_client,
    diary,
    monkeypatch,
):
    sections = {
        "ОАК": "Гемоглобин — 120 г/л",
        "Б/х крови": "Креатинин — 150 мкмоль/л",
    }

    conclusion = "ОАК:\nЗаключение по ОАК.\n\nБ/х крови:\nЗаключение по биохимии."

    monkeypatch.setattr(
        laboratory_service,
        "generate_laboratory_ai_sections",
        Mock(return_value=sections),
    )

    analyzer = Mock(return_value=conclusion)

    monkeypatch.setattr(
        laboratory_routes,
        "analyze_laboratory_sections",
        analyzer,
    )

    response = auth_client.post(
        f"{BASE_URL}/diary/{diary.id}/analyze",
        json={
            "source_text": "Исходный текст",
        },
    )

    assert response.status_code == 200

    assert response.get_json() == {
        "success": True,
        "conclusion": conclusion,
    }

    analyzer.assert_called_once_with(sections)


def test_analyze_does_not_create_source(
    auth_client,
    diary,
    monkeypatch,
):
    monkeypatch.setattr(
        laboratory_service,
        "generate_laboratory_ai_sections",
        Mock(return_value={"ОАК": "Исследования"}),
    )

    monkeypatch.setattr(
        laboratory_routes,
        "analyze_laboratory_sections",
        Mock(return_value="Заключение"),
    )

    response = auth_client.post(
        f"{BASE_URL}/diary/{diary.id}/analyze",
        json={
            "source_text": "Исходный текст",
        },
    )

    assert response.status_code == 200

    assert (
        LaboratorySource.query.filter_by(
            diary_id=diary.id,
        ).count()
        == 0
    )


def test_analyze_does_not_modify_existing_source(
    auth_client,
    diary,
    laboratory_source,
    monkeypatch,
):
    original_text = laboratory_source.source_text
    original_result = laboratory_source.result_text
    original_conclusion = laboratory_source.ai_conclusion

    monkeypatch.setattr(
        laboratory_service,
        "generate_laboratory_ai_sections",
        Mock(return_value={"ОАК": "Новые исследования"}),
    )

    monkeypatch.setattr(
        laboratory_routes,
        "analyze_laboratory_sections",
        Mock(return_value="Новое заключение"),
    )

    response = auth_client.post(
        f"{BASE_URL}/diary/{diary.id}/analyze",
        json={
            "source_text": "Новые исследования",
        },
    )

    assert response.status_code == 200

    db.session.refresh(laboratory_source)

    assert laboratory_source.source_text == original_text
    assert laboratory_source.result_text == original_result
    assert laboratory_source.ai_conclusion == original_conclusion


def test_analyze_no_laboratory_results(
    auth_client,
    diary,
    monkeypatch,
):
    generator = Mock(return_value={})
    analyzer = Mock()

    monkeypatch.setattr(
        laboratory_service,
        "generate_laboratory_ai_sections",
        generator,
    )

    monkeypatch.setattr(
        laboratory_routes,
        "analyze_laboratory_sections",
        analyzer,
    )

    response = auth_client.post(
        f"{BASE_URL}/diary/{diary.id}/analyze",
        json={
            "source_text": "Произвольный текст",
        },
    )

    assert response.status_code == 400

    assert response.get_json() == {
        "error": "Лабораторные показатели не найдены.",
    }

    generator.assert_called_once()
    analyzer.assert_not_called()


@pytest.mark.parametrize(
    "exception",
    [
        RuntimeError("Ошибка Gemini"),
        TimeoutError("Превышено время ожидания"),
        ConnectionError("Нет подключения"),
        ValueError("Некорректный ответ"),
    ],
)
def test_analyze_ai_error(
    auth_client,
    diary,
    monkeypatch,
    exception,
):
    monkeypatch.setattr(
        laboratory_service,
        "generate_laboratory_ai_sections",
        Mock(return_value={"ОАК": "Исследования"}),
    )

    monkeypatch.setattr(
        laboratory_routes,
        "analyze_laboratory_sections",
        Mock(side_effect=exception),
    )

    response = auth_client.post(
        f"{BASE_URL}/diary/{diary.id}/analyze",
        json={
            "source_text": "Исходный текст",
        },
    )

    assert response.status_code == 502

    assert response.get_json() == {
        "error": "Не удалось выполнить ИИ-анализ.",
    }


def test_analyze_generation_error(
    auth_client,
    diary,
    monkeypatch,
):
    generator = Mock(
        side_effect=ValueError("Ошибка парсера"),
    )

    analyzer = Mock()

    monkeypatch.setattr(
        laboratory_service,
        "generate_laboratory_ai_sections",
        generator,
    )

    monkeypatch.setattr(
        laboratory_routes,
        "analyze_laboratory_sections",
        analyzer,
    )

    response = auth_client.post(
        f"{BASE_URL}/diary/{diary.id}/analyze",
        json={
            "source_text": "Исходный текст",
        },
    )

    assert response.status_code == 502

    assert response.get_json() == {
        "error": "Не удалось выполнить ИИ-анализ.",
    }

    analyzer.assert_not_called()


def test_analyze_does_not_expose_exception_details(
    auth_client,
    diary,
    monkeypatch,
):
    monkeypatch.setattr(
        laboratory_service,
        "generate_laboratory_ai_sections",
        Mock(return_value={"ОАК": "Исследования"}),
    )

    monkeypatch.setattr(
        laboratory_routes,
        "analyze_laboratory_sections",
        Mock(
            side_effect=RuntimeError(
                "Confidential exception details",
            ),
        ),
    )

    response = auth_client.post(
        f"{BASE_URL}/diary/{diary.id}/analyze",
        json={
            "source_text": "Исходный текст",
        },
    )

    assert response.status_code == 502

    assert b"Confidential exception details" not in (response.data)
