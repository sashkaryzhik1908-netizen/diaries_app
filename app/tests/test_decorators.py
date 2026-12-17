from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from werkzeug.exceptions import Forbidden

from app import decorators
from app.decorators import admin_required, superuser_required


@pytest.fixture
def set_current_user(monkeypatch):
    def configure(
        is_authenticated=False,
        is_admin=False,
        is_superuser=False,
    ):
        user = SimpleNamespace(
            is_authenticated=is_authenticated,
            is_admin=is_admin,
            is_superuser=is_superuser,
        )

        monkeypatch.setattr(
            decorators,
            "current_user",
            user,
        )

        return user

    return configure


@pytest.mark.parametrize(
    ("is_authenticated", "is_admin", "is_superuser", "allowed"),
    [
        (False, False, False, False),
        (False, False, True, False),
        (False, True, False, False),
        (False, True, True, False),
        (True, False, False, False),
        (True, False, True, False),
        (True, True, False, True),
        (True, True, True, True),
    ],
)
def test_admin_required_permissions(
    set_current_user,
    is_authenticated,
    is_admin,
    is_superuser,
    allowed,
):
    set_current_user(
        is_authenticated=is_authenticated,
        is_admin=is_admin,
        is_superuser=is_superuser,
    )

    view = Mock(return_value="success")
    decorated_view = admin_required(view)

    if allowed:
        assert decorated_view() == "success"
        view.assert_called_once_with()
    else:
        with pytest.raises(Forbidden) as error:
            decorated_view()

        assert error.value.code == 403
        view.assert_not_called()


@pytest.mark.parametrize(
    ("is_authenticated", "is_admin", "is_superuser", "allowed"),
    [
        (False, False, False, False),
        (False, False, True, False),
        (False, True, False, False),
        (False, True, True, False),
        (True, False, False, False),
        (True, False, True, True),
        (True, True, False, False),
        (True, True, True, True),
    ],
)
def test_superuser_required_permissions(
    set_current_user,
    is_authenticated,
    is_admin,
    is_superuser,
    allowed,
):
    set_current_user(
        is_authenticated=is_authenticated,
        is_admin=is_admin,
        is_superuser=is_superuser,
    )

    view = Mock(return_value="success")
    decorated_view = superuser_required(view)

    if allowed:
        assert decorated_view() == "success"
        view.assert_called_once_with()
    else:
        with pytest.raises(Forbidden) as error:
            decorated_view()

        assert error.value.code == 403
        view.assert_not_called()


@pytest.mark.parametrize(
    "decorator",
    [admin_required, superuser_required],
)
def test_decorator_passes_positional_arguments(
    decorator,
    set_current_user,
):
    set_current_user(
        is_authenticated=True,
        is_admin=True,
        is_superuser=True,
    )

    view = Mock(return_value="success")
    decorated_view = decorator(view)

    result = decorated_view(1, 2, 3)

    assert result == "success"
    view.assert_called_once_with(1, 2, 3)


@pytest.mark.parametrize(
    "decorator",
    [admin_required, superuser_required],
)
def test_decorator_passes_keyword_arguments(
    decorator,
    set_current_user,
):
    set_current_user(
        is_authenticated=True,
        is_admin=True,
        is_superuser=True,
    )

    view = Mock(return_value="success")
    decorated_view = decorator(view)

    result = decorated_view(
        diary_id=1,
        category_id=2,
    )

    assert result == "success"

    view.assert_called_once_with(
        diary_id=1,
        category_id=2,
    )


@pytest.mark.parametrize(
    "decorator",
    [admin_required, superuser_required],
)
def test_decorator_passes_mixed_arguments(
    decorator,
    set_current_user,
):
    set_current_user(
        is_authenticated=True,
        is_admin=True,
        is_superuser=True,
    )

    view = Mock(return_value="success")
    decorated_view = decorator(view)

    result = decorated_view(
        1,
        2,
        category_id=3,
    )

    assert result == "success"

    view.assert_called_once_with(
        1,
        2,
        category_id=3,
    )


@pytest.mark.parametrize(
    "decorator",
    [admin_required, superuser_required],
)
@pytest.mark.parametrize(
    "return_value",
    [
        None,
        "",
        "success",
        123,
        {"success": True},
        ("success", 200),
    ],
)
def test_decorator_preserves_return_value(
    decorator,
    set_current_user,
    return_value,
):
    set_current_user(
        is_authenticated=True,
        is_admin=True,
        is_superuser=True,
    )

    view = Mock(return_value=return_value)
    decorated_view = decorator(view)

    assert decorated_view() is return_value


@pytest.mark.parametrize(
    "decorator",
    [admin_required, superuser_required],
)
def test_decorator_preserves_function_metadata(decorator):
    def example_view(diary_id: int) -> str:
        """Пример декорируемой функции."""
        return str(diary_id)

    decorated_view = decorator(example_view)

    assert decorated_view.__name__ == example_view.__name__
    assert decorated_view.__doc__ == example_view.__doc__
    assert decorated_view.__module__ == example_view.__module__
    assert decorated_view.__qualname__ == example_view.__qualname__
    assert decorated_view.__annotations__ == example_view.__annotations__
    assert decorated_view.__wrapped__ is example_view


@pytest.mark.parametrize(
    "decorator",
    [admin_required, superuser_required],
)
def test_decorator_propagates_view_exception(
    decorator,
    set_current_user,
):
    set_current_user(
        is_authenticated=True,
        is_admin=True,
        is_superuser=True,
    )

    exception = RuntimeError("Ошибка представления")
    view = Mock(side_effect=exception)

    decorated_view = decorator(view)

    with pytest.raises(RuntimeError) as error:
        decorated_view()

    assert error.value is exception

    view.assert_called_once_with()


@pytest.mark.parametrize(
    "decorator",
    [admin_required, superuser_required],
)
def test_decorator_does_not_execute_unauthorized_view(
    decorator,
    set_current_user,
):
    set_current_user(
        is_authenticated=True,
        is_admin=False,
        is_superuser=False,
    )

    view = Mock()
    decorated_view = decorator(view)

    with pytest.raises(Forbidden):
        decorated_view(
            1,
            diary_id=2,
        )

    view.assert_not_called()


@pytest.mark.parametrize(
    "decorator",
    [admin_required, superuser_required],
)
def test_decorator_checks_permissions_on_every_call(
    decorator,
    set_current_user,
):
    user = set_current_user(
        is_authenticated=True,
        is_admin=True,
        is_superuser=True,
    )

    view = Mock(return_value="success")
    decorated_view = decorator(view)

    assert decorated_view() == "success"

    user.is_admin = False
    user.is_superuser = False

    with pytest.raises(Forbidden):
        decorated_view()

    view.assert_called_once_with()


@pytest.mark.parametrize(
    "decorator",
    [admin_required, superuser_required],
)
def test_decorator_checks_authentication_on_every_call(
    decorator,
    set_current_user,
):
    user = set_current_user(
        is_authenticated=True,
        is_admin=True,
        is_superuser=True,
    )

    view = Mock(return_value="success")
    decorated_view = decorator(view)

    assert decorated_view() == "success"

    user.is_authenticated = False

    with pytest.raises(Forbidden):
        decorated_view()

    view.assert_called_once_with()


@pytest.mark.parametrize(
    "decorator",
    [admin_required, superuser_required],
)
def test_decorator_short_circuits_for_anonymous_user(
    decorator,
    monkeypatch,
):
    user = SimpleNamespace(
        is_authenticated=False,
    )

    monkeypatch.setattr(
        decorators,
        "current_user",
        user,
    )

    view = Mock()
    decorated_view = decorator(view)

    with pytest.raises(Forbidden):
        decorated_view()

    view.assert_not_called()
