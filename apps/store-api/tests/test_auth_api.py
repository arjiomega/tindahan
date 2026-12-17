import uuid
from datetime import datetime, timedelta, timezone

import jwt
from httpx import AsyncClient

from app.core.config import get_settings
from app.modules.auth.security import ALGORITHM, ISSUER
from conftest import OWNER_EMAIL, STAFF_EMAIL, TEST_PASSWORD

AUTH = "/api/v1/auth"
ITEMS = "/api/v1/items"
ORDERS = "/api/v1/orders"


async def test_login_returns_token_and_user(
    client: AsyncClient,
    owner_headers: dict[str, str],
) -> None:
    response = await client.post(
        f"{AUTH}/login",
        json={"email": OWNER_EMAIL, "password": TEST_PASSWORD},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == 720 * 60
    assert body["access_token"]
    assert body["user"]["email"] == OWNER_EMAIL
    assert body["user"]["role"] == "owner"
    assert body["user"]["is_active"] is True

    me = await client.get(
        f"{AUTH}/me",
        headers={"Authorization": f"Bearer {body['access_token']}"},
    )
    assert me.status_code == 200
    assert me.json() == body["user"]


async def test_login_normalizes_email_case(
    client: AsyncClient,
    owner_headers: dict[str, str],
) -> None:
    response = await client.post(
        f"{AUTH}/login",
        json={"email": OWNER_EMAIL.upper(), "password": TEST_PASSWORD},
    )

    assert response.status_code == 200


async def test_login_rejects_wrong_password(
    client: AsyncClient,
    owner_headers: dict[str, str],
) -> None:
    response = await client.post(
        f"{AUTH}/login",
        json={"email": OWNER_EMAIL, "password": "wrong-password"},
    )

    assert response.status_code == 401
    assert response.json() == {"detail": "invalid credentials"}
    assert response.headers["www-authenticate"] == "Bearer"


async def test_login_rejects_unknown_email(
    client: AsyncClient,
    clean_db: None,
) -> None:
    response = await client.post(
        f"{AUTH}/login",
        json={"email": "nobody@example.com", "password": TEST_PASSWORD},
    )

    assert response.status_code == 401
    assert response.json() == {"detail": "invalid credentials"}


async def test_login_validation_errors(
    client: AsyncClient,
    clean_db: None,
) -> None:
    invalid_payloads = [
        {"email": "not-an-email", "password": TEST_PASSWORD},
        {"email": "owner@example.com", "password": ""},
        {"email": "owner@example.com"},
    ]

    for payload in invalid_payloads:
        response = await client.post(f"{AUTH}/login", json=payload)
        assert response.status_code == 422, payload


async def test_me_returns_current_user(
    client: AsyncClient,
    owner_headers: dict[str, str],
) -> None:
    response = await client.get(f"{AUTH}/me", headers=owner_headers)

    assert response.status_code == 200
    body = response.json()
    assert body["email"] == OWNER_EMAIL
    assert body["role"] == "owner"


async def test_me_requires_authentication(
    client: AsyncClient,
    clean_db: None,
) -> None:
    missing = await client.get(f"{AUTH}/me")
    malformed = await client.get(
        f"{AUTH}/me",
        headers={"Authorization": "Bearer not-a-token"},
    )
    wrong_scheme = await client.get(
        f"{AUTH}/me",
        headers={"Authorization": "Basic abc"},
    )

    for response in (missing, malformed, wrong_scheme):
        assert response.status_code == 401
        assert response.json() == {"detail": "not authenticated"}
        assert response.headers["www-authenticate"] == "Bearer"


async def test_me_rejects_expired_token(
    client: AsyncClient,
    owner_headers: dict[str, str],
) -> None:
    me = await client.get(f"{AUTH}/me", headers=owner_headers)
    owner_id = me.json()["id"]
    settings = get_settings()
    now = datetime.now(timezone.utc)
    token = jwt.encode(
        {
            "sub": owner_id,
            "role": "owner",
            "iss": ISSUER,
            "iat": now - timedelta(hours=2),
            "exp": now - timedelta(hours=1),
        },
        settings.jwt_secret.get_secret_value(),
        algorithm=ALGORITHM,
    )

    response = await client.get(
        f"{AUTH}/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401


async def test_me_rejects_token_for_unknown_user(
    client: AsyncClient,
    clean_db: None,
) -> None:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    token = jwt.encode(
        {
            "sub": str(uuid.uuid4()),
            "role": "owner",
            "iss": ISSUER,
            "iat": now,
            "exp": now + timedelta(hours=1),
        },
        settings.jwt_secret.get_secret_value(),
        algorithm=ALGORITHM,
    )

    response = await client.get(
        f"{AUTH}/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401


async def test_anonymous_cannot_write_catalog(
    client: AsyncClient,
    clean_db: None,
) -> None:
    item_id = uuid.uuid4()
    responses = [
        await client.post(
            ITEMS,
            json={"name": "Coke", "price": "65.00", "stock": 1},
        ),
        await client.patch(f"{ITEMS}/{item_id}", json={"name": "Coke"}),
        await client.post(f"{ITEMS}/{item_id}/archive"),
    ]

    for response in responses:
        assert response.status_code == 401


async def test_staff_cannot_write_catalog(
    client: AsyncClient,
    staff_headers: dict[str, str],
) -> None:
    response = await client.post(
        ITEMS,
        headers=staff_headers,
        json={"name": "Coke", "price": "65.00", "stock": 1},
    )

    assert response.status_code == 403
    assert response.json() == {"detail": "forbidden"}


async def test_public_reads_and_checkout_do_not_require_auth(
    client: AsyncClient,
    owner_headers: dict[str, str],
) -> None:
    item_response = await client.post(
        ITEMS,
        headers=owner_headers,
        json={"name": "Coke", "price": "65.00", "stock": 10},
    )
    assert item_response.status_code == 201
    item = item_response.json()

    list_response = await client.get(ITEMS)
    assert list_response.status_code == 200
    get_response = await client.get(f"{ITEMS}/{item['id']}")
    assert get_response.status_code == 200

    checkout = await client.post(
        ORDERS,
        json={"items": [{"item_id": item["id"], "quantity": 2}]},
    )
    assert checkout.status_code == 201
    order = checkout.json()

    order_response = await client.get(f"{ORDERS}/{order['id']}")
    assert order_response.status_code == 200


async def test_anonymous_and_staff_cannot_pay_or_cancel(
    client: AsyncClient,
    owner_headers: dict[str, str],
    staff_headers: dict[str, str],
) -> None:
    item_response = await client.post(
        ITEMS,
        headers=owner_headers,
        json={"name": "Coke", "price": "65.00", "stock": 10},
    )
    assert item_response.status_code == 201
    item = item_response.json()
    checkout = await client.post(
        ORDERS,
        json={"items": [{"item_id": item["id"], "quantity": 1}]},
    )
    assert checkout.status_code == 201
    order_id = checkout.json()["id"]

    for action in ("pay", "cancel"):
        anonymous = await client.post(f"{ORDERS}/{order_id}/{action}")
        assert anonymous.status_code == 401

        staff = await client.post(
            f"{ORDERS}/{order_id}/{action}",
            headers=staff_headers,
        )
        assert staff.status_code == 403

    owner_pay = await client.post(
        f"{ORDERS}/{order_id}/pay",
        headers=owner_headers,
    )
    assert owner_pay.status_code == 200
    assert owner_pay.json()["status"] == "paid"
