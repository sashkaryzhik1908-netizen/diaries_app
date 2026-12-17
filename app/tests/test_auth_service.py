from datetime import datetime

import pytest
from sqlalchemy.exc import IntegrityError
from werkzeug.security import (
    check_password_hash,
    generate_password_hash,
)

from app.extensions import db
from app.models import Diary, User
from app.services.auth_service import (
    authenticate_user,
    create_user,
    delete_user,
    get_user_by_username,
    get_user_diaries,
    update_user,
)


@pytest.fixture
def app_context(app):
    with app.app_context():
        yield


@pytest.fixture
def user(app_context):
    user = User(
        username="test_user",
        name="Иванов И.И.",
        password=generate_password_hash("password123"),
        is_admin=False,
        is_superuser=False,
    )

    db.session.add(user)
    db.session.commit()

    return user


@pytest.fixture
def second_user(app_context):
    user = User(
        username="second_user",
        name="Петров П.П.",
        password=generate_password_hash("password456"),
        is_admin=False,
        is_superuser=False,
    )

    db.session.add(user)
    db.session.commit()

    return user


@pytest.fixture
def diary(user):
    diary = Diary(
        user_id=user.id,
        number=1,
        created_at=datetime(2026, 12, 17, 10, 0),
    )

    db.session.add(diary)
    db.session.commit()

    return diary


@pytest.fixture
def second_diary(user):
    diary = Diary(
        user_id=user.id,
        number=2,
        created_at=datetime(2026, 12, 17, 11, 0),
    )

    db.session.add(diary)
    db.session.commit()

    return diary


@pytest.fixture
def foreign_diary(second_user):
    diary = Diary(
        user_id=second_user.id,
        number=1,
        created_at=datetime(2026, 12, 17, 12, 0),
    )

    db.session.add(diary)
    db.session.commit()

    return diary


def test_get_user_by_username(user):
    result = get_user_by_username("test_user")

    assert result is not None
    assert result.id == user.id
    assert result.username == user.username


def test_get_user_by_username_empty_database(app_context):
    assert get_user_by_username("test_user") is None


@pytest.mark.parametrize(
    "username",
    [
        "nonexistent",
        "",
        " ",
        "TEST_USER",
        "test",
        "test_user ",
        " test_user",
        None,
    ],
)
def test_get_user_by_username_not_found(user, username):
    assert get_user_by_username(username) is None


def test_get_user_by_username_multiple_users(
    user,
    second_user,
):
    assert get_user_by_username("test_user").id == user.id

    assert get_user_by_username("second_user").id == second_user.id


def test_get_user_by_username_sql_injection(user):
    result = get_user_by_username("' OR 1=1 --")

    assert result is None
    assert User.query.count() == 1


def test_authenticate_user_success(user):
    result = authenticate_user(
        "test_user",
        "password123",
    )

    assert result is not None
    assert result.id == user.id


@pytest.mark.parametrize(
    "password",
    [
        "wrong_password",
        "",
        " ",
        "PASSWORD123",
        "password123 ",
        " password123",
        "password12",
    ],
)
def test_authenticate_user_wrong_password(user, password):
    result = authenticate_user(
        "test_user",
        password,
    )

    assert result is None


@pytest.mark.parametrize(
    "username",
    [
        "nonexistent",
        "",
        " ",
        "TEST_USER",
        None,
    ],
)
def test_authenticate_nonexistent_user(user, username):
    result = authenticate_user(
        username,
        "password123",
    )

    assert result is None


def test_authenticate_empty_database(app_context):
    assert (
        authenticate_user(
            "test_user",
            "password123",
        )
        is None
    )


def test_authenticate_users_independently(
    user,
    second_user,
):
    assert (
        authenticate_user(
            user.username,
            "password123",
        ).id
        == user.id
    )

    assert (
        authenticate_user(
            second_user.username,
            "password456",
        ).id
        == second_user.id
    )


def test_authenticate_with_another_users_password(
    user,
    second_user,
):
    assert (
        authenticate_user(
            user.username,
            "password456",
        )
        is None
    )


def test_authenticate_does_not_change_user(user):
    original_password = user.password
    original_name = user.name

    authenticate_user(
        user.username,
        "password123",
    )

    db.session.refresh(user)

    assert user.password == original_password
    assert user.name == original_name


def test_create_user(app_context):
    user = create_user(
        username="new_user",
        name="Сидоров С.С.",
        password="new_password",
    )

    assert user.id is not None
    assert user.username == "new_user"
    assert user.name == "Сидоров С.С."


def test_create_user_saved_to_database(app_context):
    user = create_user(
        username="new_user",
        name="Сидоров С.С.",
        password="new_password",
    )

    user_id = user.id

    db.session.remove()

    saved_user = db.session.get(User, user_id)

    assert saved_user is not None
    assert saved_user.username == "new_user"
    assert saved_user.name == "Сидоров С.С."


def test_create_user_hashes_password(app_context):
    user = create_user(
        username="new_user",
        name="Сидоров С.С.",
        password="new_password",
    )

    assert user.password != "new_password"

    assert check_password_hash(
        user.password,
        "new_password",
    )


def test_create_user_default_permissions(app_context):
    user = create_user(
        username="new_user",
        name="Сидоров С.С.",
        password="new_password",
    )

    assert user.is_admin is False
    assert user.is_superuser is False


def test_create_user_can_authenticate(app_context):
    user = create_user(
        username="new_user",
        name="Сидоров С.С.",
        password="new_password",
    )

    result = authenticate_user(
        "new_user",
        "new_password",
    )

    assert result is not None
    assert result.id == user.id


def test_create_multiple_users(app_context):
    first = create_user(
        "first",
        "Первый пользователь",
        "password",
    )

    second = create_user(
        "second",
        "Второй пользователь",
        "password",
    )

    assert first.id != second.id
    assert User.query.count() == 2


def test_create_users_have_independent_password_hashes(
    app_context,
):
    first = create_user(
        "first",
        "Первый пользователь",
        "same_password",
    )

    second = create_user(
        "second",
        "Второй пользователь",
        "same_password",
    )

    assert first.password != second.password

    assert check_password_hash(
        first.password,
        "same_password",
    )

    assert check_password_hash(
        second.password,
        "same_password",
    )


def test_create_duplicate_username(user):
    with pytest.raises(IntegrityError):
        create_user(
            username=user.username,
            name="Другой пользователь",
            password="new_password",
        )

    db.session.rollback()

    assert User.query.count() == 1


def test_update_user_username(user):
    result = update_user(
        user=user,
        username="updated_user",
        name=user.name,
    )

    assert result is True

    db.session.refresh(user)

    assert user.username == "updated_user"


def test_update_user_name(user):
    result = update_user(
        user=user,
        username=user.username,
        name="Сидоров С.С.",
    )

    assert result is True

    db.session.refresh(user)

    assert user.name == "Сидоров С.С."


def test_update_user_username_and_name(user):
    result = update_user(
        user=user,
        username="updated_user",
        name="Сидоров С.С.",
    )

    assert result is True

    db.session.refresh(user)

    assert user.username == "updated_user"
    assert user.name == "Сидоров С.С."


def test_update_user_same_username(user):
    result = update_user(
        user=user,
        username=user.username,
        name="Новое имя",
    )

    assert result is True
    assert user.name == "Новое имя"


def test_update_user_without_changes(user):
    result = update_user(
        user=user,
        username=user.username,
        name=user.name,
    )

    assert result is True


def test_update_user_password(user):
    old_hash = user.password

    result = update_user(
        user=user,
        username=user.username,
        name=user.name,
        password="new_password",
    )

    assert result is True

    db.session.refresh(user)

    assert user.password != old_hash
    assert user.password != "new_password"

    assert check_password_hash(
        user.password,
        "new_password",
    )

    assert not check_password_hash(
        user.password,
        "password123",
    )


@pytest.mark.parametrize(
    "password",
    [
        None,
        "",
    ],
)
def test_update_user_preserves_password(user, password):
    original_hash = user.password

    result = update_user(
        user=user,
        username="updated_user",
        name="Новое имя",
        password=password,
    )

    assert result is True

    db.session.refresh(user)

    assert user.password == original_hash


def test_update_user_without_password_argument(user):
    original_hash = user.password

    update_user(
        user=user,
        username="updated_user",
        name="Новое имя",
    )

    db.session.refresh(user)

    assert user.password == original_hash


def test_update_user_all_fields(user):
    result = update_user(
        user=user,
        username="updated_user",
        name="Сидоров С.С.",
        password="new_password",
    )

    assert result is True

    db.session.refresh(user)

    assert user.username == "updated_user"
    assert user.name == "Сидоров С.С."

    assert check_password_hash(
        user.password,
        "new_password",
    )


def test_update_user_duplicate_username(
    user,
    second_user,
):
    result = update_user(
        user=user,
        username=second_user.username,
        name="Новое имя",
    )

    assert result is False


def test_update_duplicate_username_preserves_all_fields(
    user,
    second_user,
):
    original_username = user.username
    original_name = user.name
    original_password = user.password

    result = update_user(
        user=user,
        username=second_user.username,
        name="Новое имя",
        password="new_password",
    )

    assert result is False

    db.session.refresh(user)

    assert user.username == original_username
    assert user.name == original_name
    assert user.password == original_password


def test_update_user_does_not_modify_other_user(
    user,
    second_user,
):
    original_username = second_user.username
    original_name = second_user.name
    original_password = second_user.password

    update_user(
        user=user,
        username=second_user.username,
        name="Новое имя",
        password="new_password",
    )

    db.session.refresh(second_user)

    assert second_user.username == original_username
    assert second_user.name == original_name
    assert second_user.password == original_password


def test_update_user_preserves_permissions(user):
    user.is_admin = True
    user.is_superuser = True

    db.session.commit()

    update_user(
        user=user,
        username="updated_user",
        name="Новое имя",
        password="new_password",
    )

    db.session.refresh(user)

    assert user.is_admin is True
    assert user.is_superuser is True


def test_authenticate_after_username_update(user):
    update_user(
        user=user,
        username="updated_user",
        name=user.name,
    )

    assert (
        authenticate_user(
            "test_user",
            "password123",
        )
        is None
    )

    assert (
        authenticate_user(
            "updated_user",
            "password123",
        ).id
        == user.id
    )


def test_authenticate_after_password_update(user):
    update_user(
        user=user,
        username=user.username,
        name=user.name,
        password="new_password",
    )

    assert (
        authenticate_user(
            user.username,
            "password123",
        )
        is None
    )

    assert (
        authenticate_user(
            user.username,
            "new_password",
        ).id
        == user.id
    )


def test_update_user_persists_changes(user):
    user_id = user.id

    update_user(
        user=user,
        username="updated_user",
        name="Новое имя",
    )

    db.session.remove()

    saved_user = db.session.get(User, user_id)

    assert saved_user.username == "updated_user"
    assert saved_user.name == "Новое имя"


def test_delete_user(user):
    user_id = user.id

    delete_user(user)

    assert db.session.get(User, user_id) is None


def test_delete_user_persists_changes(user):
    user_id = user.id

    delete_user(user)

    db.session.remove()

    assert db.session.get(User, user_id) is None


def test_delete_user_preserves_other_users(
    user,
    second_user,
):
    user_id = user.id
    second_user_id = second_user.id

    delete_user(user)

    assert db.session.get(User, user_id) is None

    assert (
        db.session.get(
            User,
            second_user_id,
        )
        is not None
    )

    assert User.query.count() == 1


def test_deleted_user_cannot_authenticate(user):
    username = user.username

    delete_user(user)

    assert (
        authenticate_user(
            username,
            "password123",
        )
        is None
    )


def test_deleted_username_can_be_reused(user):
    username = user.username

    delete_user(user)

    new_user = create_user(
        username=username,
        name="Новый пользователь",
        password="new_password",
    )

    assert new_user.username == username

    assert check_password_hash(
        new_user.password,
        "new_password",
    )

    assert User.query.count() == 1


def test_get_user_diaries_empty(user):
    assert get_user_diaries(user.id) == []


def test_get_user_diaries_single(user, diary):
    result = get_user_diaries(user.id)

    assert len(result) == 1
    assert result[0].id == diary.id


def test_get_user_diaries_multiple(
    user,
    diary,
    second_diary,
):
    result = get_user_diaries(user.id)

    assert len(result) == 2

    assert {item.id for item in result} == {
        diary.id,
        second_diary.id,
    }


def test_get_user_diaries_filters_by_user(
    user,
    diary,
    second_diary,
    foreign_diary,
):
    result = get_user_diaries(user.id)

    assert len(result) == 2

    assert all(item.user_id == user.id for item in result)

    assert foreign_diary.id not in {item.id for item in result}


def test_get_user_diaries_second_user(
    second_user,
    diary,
    foreign_diary,
):
    result = get_user_diaries(second_user.id)

    assert len(result) == 1
    assert result[0].id == foreign_diary.id


def test_get_user_diaries_only_foreign_diaries(
    user,
    foreign_diary,
):
    assert get_user_diaries(user.id) == []


@pytest.mark.parametrize(
    "user_id",
    [
        999999,
        -1,
        0,
        None,
    ],
)
def test_get_user_diaries_nonexistent_user(
    diary,
    user_id,
):
    assert get_user_diaries(user_id) == []


def test_get_user_diaries_after_username_update(
    user,
    diary,
):
    user_id = user.id

    update_user(
        user=user,
        username="updated_user",
        name=user.name,
    )

    result = get_user_diaries(user_id)

    assert len(result) == 1
    assert result[0].id == diary.id


def test_get_user_diaries_returns_diary_objects(
    user,
    diary,
):
    result = get_user_diaries(user.id)

    assert isinstance(result[0], Diary)


def test_get_user_diaries_does_not_modify_database(
    user,
    diary,
    foreign_diary,
):
    original_count = Diary.query.count()

    get_user_diaries(user.id)

    assert Diary.query.count() == original_count
