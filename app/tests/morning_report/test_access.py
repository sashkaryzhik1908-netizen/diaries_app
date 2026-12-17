from urllib.parse import urlsplit

import pytest
from flask import g
from werkzeug.security import generate_password_hash

from app.extensions import db
from app.models import User
from morning_report.models import MorningReport

BASE_URL = "/morning-reports"

GET_ROUTES = [
    "/",
    "/patients/",
    "/patients/archive/",
    "/patients/create/",
    "/patients/1/edit/",
    "/create/",
    "/1/",
    "/1/edit/",
    "/1/patients/add/",
    "/1/patients/create/",
    "/1/patients/1/edit/",
    "/1/patients/1/laboratory/",
    "/1/patients/1/fluid-balance/",
    "/1/export/",
]

POST_ROUTES = [
    "/patients/create/",
    "/patients/1/edit/",
    "/patients/1/deactivate/",
    "/patients/1/activate/",
    "/patients/1/delete/",
    "/create/",
    "/1/edit/",
    "/1/delete/",
    "/1/patients/add/",
    "/1/patients/create/",
    "/1/patients/1/edit/",
    "/1/patients/1/delete/",
    "/1/patients/1/laboratory/",
    "/1/patients/1/fluid-balance/",
    "/1/patients/1/fluid-balance/add/",
    "/1/patients/1/fluid-balance/1/delete/",
]

POST_ONLY_ROUTES = [
    "/patients/1/deactivate/",
    "/patients/1/activate/",
    "/patients/1/delete/",
    "/1/delete/",
    "/1/patients/1/delete/",
    "/1/patients/1/fluid-balance/add/",
    "/1/patients/1/fluid-balance/1/delete/",
]


@pytest.mark.parametrize("path", GET_ROUTES)
def test_guest_cannot_access_get_routes(client, path):
    response = client.get(
        f"{BASE_URL}{path}",
        follow_redirects=False,
    )

    assert response.status_code == 302
    assert urlsplit(response.location).path == "/login"


@pytest.mark.parametrize("path", POST_ROUTES)
def test_guest_cannot_access_post_routes(client, path):
    response = client.post(
        f"{BASE_URL}{path}",
        follow_redirects=False,
    )

    assert response.status_code == 302
    assert urlsplit(response.location).path == "/login"


def test_guest_cannot_create_report(client, app_context):
    response = client.post(
        f"{BASE_URL}/create/",
        data={
            "report_date": "2026-11-30",
            "initial_count": "1",
            "admitted": "0",
            "transferred": "0",
            "deceased": "0",
        },
    )

    assert response.status_code == 302
    assert MorningReport.query.count() == 0


@pytest.mark.parametrize(
    "path",
    [
        "/",
        "/patients/",
        "/patients/archive/",
        "/patients/create/",
        "/create/",
    ],
)
def test_regular_user_can_access_pages(
    auth_client,
    path,
):
    response = auth_client.get(f"{BASE_URL}{path}")

    assert response.status_code == 200


def test_regular_user_can_edit_patient(
    auth_client,
    patient,
):
    response = auth_client.get(f"{BASE_URL}/patients/{patient.id}/edit/")

    assert response.status_code == 200


@pytest.mark.parametrize(
    "suffix",
    [
        "/",
        "/edit/",
        "/patients/add/",
        "/patients/create/",
        "/export/",
    ],
)
def test_regular_user_can_access_report_pages(
    auth_client,
    morning_report,
    suffix,
):
    response = auth_client.get(f"{BASE_URL}/{morning_report.id}{suffix}")

    assert response.status_code == 200


@pytest.mark.parametrize(
    "suffix",
    [
        "/edit/",
        "/laboratory/",
        "/fluid-balance/",
    ],
)
def test_regular_user_can_access_report_patient_pages(
    auth_client,
    morning_report,
    report_patient,
    suffix,
):
    response = auth_client.get(
        f"{BASE_URL}/{morning_report.id}/patients/{report_patient.id}{suffix}"
    )

    assert response.status_code == 200


@pytest.fixture(params=[False, True])
def admin_client(client, app_context, request):
    admin = User(
        username="morning_admin",
        password=generate_password_hash("123456"),
        is_admin=True,
        is_superuser=request.param,
    )

    db.session.add(admin)
    db.session.commit()

    client.post(
        "/login",
        data={
            "username": admin.username,
            "password": "123456",
        },
    )

    with client.session_transaction() as session:
        assert session.get("_user_id") == str(admin.id)

    return client


@pytest.mark.parametrize(
    "path",
    [
        "/",
        "/patients/",
        "/patients/archive/",
        "/patients/create/",
        "/create/",
    ],
)
def test_admin_can_access_morning_report_pages(
    admin_client,
    path,
):
    response = admin_client.get(f"{BASE_URL}{path}")

    assert response.status_code == 200


def test_morning_report_is_shared_between_users(
    auth_client,
    second_user,
    patient,
    fluid_indicators,
):
    response = auth_client.post(
        f"{BASE_URL}/create/",
        data={
            "report_date": "2026-11-30",
            "initial_count": "1",
            "admitted": "0",
            "transferred": "0",
            "deceased": "0",
        },
    )

    assert response.status_code == 302

    report = MorningReport.query.one()
    report_id = report.id

    # Выходим из аккаунта первого пользователя.
    auth_client.post("/logout")
    g.pop("_login_user", None)

    # Авторизуемся под вторым пользователем.
    auth_client.post(
        "/login",
        data={
            "username": second_user.username,
            "password": "123456",
        },
    )

    with auth_client.session_transaction() as session:
        assert session.get("_user_id") == str(second_user.id)

    g.pop("_login_user", None)

    # Второй пользователь может просматривать сводку.
    response = auth_client.get(f"{BASE_URL}/{report_id}/")

    assert response.status_code == 200
    assert patient.full_name.encode() in response.data

    # Второй пользователь может редактировать сводку.
    response = auth_client.post(
        f"{BASE_URL}/{report_id}/edit/",
        data={
            "report_date": "2026-11-30",
            "initial_count": "1",
            "admitted": "2",
            "transferred": "0",
            "deceased": "0",
            "deceased_patients": "",
        },
    )

    assert response.status_code == 302

    db.session.expire_all()

    report = db.session.get(MorningReport, report_id)

    assert report.admitted == 2
    assert report.current_count == 3

    # Второй пользователь может экспортировать сводку.
    response = auth_client.get(f"{BASE_URL}/{report_id}/export/")

    assert response.status_code == 200

    # Второй пользователь может удалить сводку.
    response = auth_client.post(f"{BASE_URL}/{report_id}/delete/")

    assert response.status_code == 302
    assert db.session.get(MorningReport, report_id) is None


@pytest.mark.parametrize("path", POST_ONLY_ROUTES)
def test_post_only_routes_reject_get(
    auth_client,
    path,
):
    response = auth_client.get(f"{BASE_URL}{path}")

    assert response.status_code == 405


def test_get_request_does_not_delete_report(
    auth_client,
    morning_report,
):
    report_id = morning_report.id

    response = auth_client.get(f"{BASE_URL}/{report_id}/delete/")

    assert response.status_code == 405
    assert db.session.get(MorningReport, report_id) is not None


def test_get_request_does_not_deactivate_patient(
    auth_client,
    patient,
):
    response = auth_client.get(f"{BASE_URL}/patients/{patient.id}/deactivate/")

    assert response.status_code == 405

    db.session.refresh(patient)

    assert patient.is_active is True


@pytest.mark.parametrize(
    "path",
    [
        "/patients/999999/edit/",
        "/999999/",
        "/999999/edit/",
        "/999999/export/",
        "/999999/patients/add/",
        "/999999/patients/create/",
        "/999999/patients/1/edit/",
        "/999999/patients/1/laboratory/",
        "/999999/patients/1/fluid-balance/",
    ],
)
def test_missing_objects_return_404(
    auth_client,
    path,
):
    response = auth_client.get(f"{BASE_URL}{path}")

    assert response.status_code == 404
