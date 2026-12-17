import uuid

import pytest
from httpx import AsyncClient

ITEMS = "/api/v1/items"
ORDERS = "/api/v1/orders"


@pytest.fixture(autouse=True)
async def _authenticated(
    client: AsyncClient,
    owner_headers: dict[str, str],
) -> None:
    client.headers.update(owner_headers)


async def _create_item(
    client: AsyncClient,
    *,
    name: str = "Coke 1L",
    price: str = "65.00",
    stock: int = 10,
) -> dict:
    response = await client.post(
        ITEMS,
        json={"name": name, "price": price, "stock": stock},
    )
    assert response.status_code == 201
    return response.json()


async def _get_stock(client: AsyncClient, item_id: str) -> int:
    response = await client.get(f"{ITEMS}/{item_id}")
    assert response.status_code == 200
    return response.json()["stock"]


async def _checkout(
    client: AsyncClient,
    lines: list[dict],
    *,
    phone: str | None = None,
):
    payload: dict = {"items": lines}
    if phone is not None:
        payload["contact_phone"] = phone
    return await client.post(ORDERS, json=payload)


async def _create_order(client: AsyncClient, **kwargs) -> dict:
    item = kwargs.pop("item", None) or await _create_item(client)
    quantity = kwargs.pop("quantity", 1)
    response = await _checkout(
        client,
        [{"item_id": item["id"], "quantity": quantity}],
        **kwargs,
    )
    assert response.status_code == 201
    return response.json()


async def test_checkout_creates_order_and_decrements_stock(
    client: AsyncClient,
    clean_db: None,
) -> None:
    item = await _create_item(client, stock=10, price="65.00")

    response = await _checkout(
        client,
        [{"item_id": item["id"], "quantity": 2}],
        phone="09171234567",
    )

    assert response.status_code == 201
    body = response.json()
    assert uuid.UUID(body["id"])
    assert body["status"] == "pending"
    assert body["total_amount"] == "130.00"
    assert body["contact_phone"] == "09171234567"
    assert body["payment_reference"] is None
    assert len(body["items"]) == 1
    line = body["items"][0]
    assert uuid.UUID(line["id"])
    assert line["item_id"] == item["id"]
    assert line["item_name"] == "Coke 1L"
    assert line["unit_price"] == "65.00"
    assert line["quantity"] == 2
    assert await _get_stock(client, item["id"]) == 8

    fetched = await client.get(f"{ORDERS}/{body['id']}")
    assert fetched.status_code == 200
    assert fetched.json() == body


async def test_checkout_without_contact_phone(
    client: AsyncClient,
    clean_db: None,
) -> None:
    item = await _create_item(client)

    order = await _create_order(client, item=item)

    assert order["contact_phone"] is None


async def test_checkout_aggregates_duplicate_item_lines(
    client: AsyncClient,
    clean_db: None,
) -> None:
    item = await _create_item(client, stock=10, price="65.00")

    response = await _checkout(
        client,
        [
            {"item_id": item["id"], "quantity": 1},
            {"item_id": item["id"], "quantity": 2},
        ],
    )

    assert response.status_code == 201
    body = response.json()
    assert body["total_amount"] == "195.00"
    assert len(body["items"]) == 1
    assert body["items"][0]["quantity"] == 3
    assert await _get_stock(client, item["id"]) == 7


async def test_checkout_snapshots_item_name_and_price(
    client: AsyncClient,
    clean_db: None,
) -> None:
    item = await _create_item(client, name="Coke 1L", price="65.00")
    order = await _create_order(client, item=item)

    response = await client.patch(
        f"{ITEMS}/{item['id']}",
        json={"name": "Coke Zero", "price": "70.50"},
    )
    assert response.status_code == 200

    fetched = await client.get(f"{ORDERS}/{order['id']}")
    assert fetched.status_code == 200
    line = fetched.json()["items"][0]
    assert line["item_name"] == "Coke 1L"
    assert line["unit_price"] == "65.00"


async def test_checkout_missing_item_returns_conflict(
    client: AsyncClient,
    clean_db: None,
) -> None:
    item = await _create_item(client, stock=5)

    response = await _checkout(
        client,
        [
            {"item_id": item["id"], "quantity": 2},
            {"item_id": str(uuid.uuid4()), "quantity": 1},
        ],
    )

    assert response.status_code == 409
    assert response.json() == {"detail": "item unavailable"}
    assert await _get_stock(client, item["id"]) == 5


async def test_checkout_archived_item_returns_conflict(
    client: AsyncClient,
    clean_db: None,
) -> None:
    item = await _create_item(client, stock=5)
    await client.post(f"{ITEMS}/{item['id']}/archive")

    response = await _checkout(
        client,
        [{"item_id": item["id"], "quantity": 1}],
    )

    assert response.status_code == 409
    assert response.json() == {"detail": "item unavailable"}


async def test_checkout_insufficient_stock_rolls_back(
    client: AsyncClient,
    clean_db: None,
) -> None:
    first = await _create_item(client, name="Coke", stock=5)
    second = await _create_item(client, name="Milk", stock=2)

    response = await _checkout(
        client,
        [
            {"item_id": first["id"], "quantity": 2},
            {"item_id": second["id"], "quantity": 3},
        ],
    )

    assert response.status_code == 409
    assert response.json() == {"detail": "item unavailable"}
    assert await _get_stock(client, first["id"]) == 5
    assert await _get_stock(client, second["id"]) == 2


async def test_checkout_validation_errors(
    client: AsyncClient,
    clean_db: None,
) -> None:
    item = await _create_item(client)
    invalid_payloads = [
        {"items": []},
        {"items": [{"item_id": item["id"], "quantity": 0}]},
        {"items": [{"item_id": item["id"], "quantity": -1}]},
        {"items": [{"item_id": "not-a-uuid", "quantity": 1}]},
        {
            "items": [{"item_id": item["id"], "quantity": 1}],
            "contact_phone": "1" * 21,
        },
    ]

    for payload in invalid_payloads:
        response = await client.post(ORDERS, json=payload)
        assert response.status_code == 422, payload


async def test_get_order_not_found(
    client: AsyncClient,
    clean_db: None,
) -> None:
    response = await client.get(f"{ORDERS}/{uuid.uuid4()}")

    assert response.status_code == 404
    assert response.json() == {"detail": "order not found"}


async def test_get_order_rejects_invalid_uuid(
    client: AsyncClient,
    clean_db: None,
) -> None:
    response = await client.get(f"{ORDERS}/not-a-uuid")

    assert response.status_code == 422


async def test_pay_pending_order_records_reference(
    client: AsyncClient,
    clean_db: None,
) -> None:
    item = await _create_item(client, stock=10)
    order = await _create_order(client, item=item)

    response = await client.post(
        f"{ORDERS}/{order['id']}/pay",
        json={"payment_reference": "GCash 123456"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "paid"
    assert body["payment_reference"] == "GCash 123456"
    assert body["total_amount"] == order["total_amount"]
    assert body["items"] == order["items"]
    assert await _get_stock(client, item["id"]) == 9


async def test_pay_without_body_or_reference(
    client: AsyncClient,
    clean_db: None,
) -> None:
    item = await _create_item(client)
    order = await _create_order(client, item=item)

    response = await client.post(f"{ORDERS}/{order['id']}/pay")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "paid"
    assert body["payment_reference"] is None


async def test_pay_is_idempotent_and_keeps_reference(
    client: AsyncClient,
    clean_db: None,
) -> None:
    item = await _create_item(client, stock=10)
    order = await _create_order(client, item=item)

    first = await client.post(
        f"{ORDERS}/{order['id']}/pay",
        json={"payment_reference": "REF-1"},
    )
    second = await client.post(
        f"{ORDERS}/{order['id']}/pay",
        json={"payment_reference": "REF-2"},
    )

    assert first.status_code == 200
    assert second.status_code == 200
    assert second.json()["status"] == "paid"
    assert second.json()["payment_reference"] == "REF-1"
    assert await _get_stock(client, item["id"]) == 9


async def test_pay_cancelled_order_returns_conflict(
    client: AsyncClient,
    clean_db: None,
) -> None:
    item = await _create_item(client)
    order = await _create_order(client, item=item)
    await client.post(f"{ORDERS}/{order['id']}/cancel")

    response = await client.post(f"{ORDERS}/{order['id']}/pay")

    assert response.status_code == 409
    assert response.json() == {"detail": "order cannot be changed"}


async def test_pay_missing_order_returns_not_found(
    client: AsyncClient,
    clean_db: None,
) -> None:
    response = await client.post(f"{ORDERS}/{uuid.uuid4()}/pay")

    assert response.status_code == 404
    assert response.json() == {"detail": "order not found"}


async def test_cancel_pending_order_restores_stock(
    client: AsyncClient,
    clean_db: None,
) -> None:
    item = await _create_item(client, stock=10)
    order = await _create_order(client, item=item, quantity=2)
    assert await _get_stock(client, item["id"]) == 8

    response = await client.post(f"{ORDERS}/{order['id']}/cancel")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "cancelled"
    assert await _get_stock(client, item["id"]) == 10


async def test_cancel_is_idempotent_and_restores_stock_once(
    client: AsyncClient,
    clean_db: None,
) -> None:
    item = await _create_item(client, stock=10)
    order = await _create_order(client, item=item, quantity=2)

    first = await client.post(f"{ORDERS}/{order['id']}/cancel")
    second = await client.post(f"{ORDERS}/{order['id']}/cancel")

    assert first.status_code == 200
    assert first.json()["status"] == "cancelled"
    assert second.status_code == 200
    assert second.json()["status"] == "cancelled"
    assert await _get_stock(client, item["id"]) == 10


async def test_cancel_paid_order_returns_conflict(
    client: AsyncClient,
    clean_db: None,
) -> None:
    item = await _create_item(client, stock=10)
    order = await _create_order(client, item=item)
    await client.post(f"{ORDERS}/{order['id']}/pay")

    response = await client.post(f"{ORDERS}/{order['id']}/cancel")

    assert response.status_code == 409
    assert response.json() == {"detail": "order cannot be changed"}
    fetched = await client.get(f"{ORDERS}/{order['id']}")
    assert fetched.json()["status"] == "paid"
    assert await _get_stock(client, item["id"]) == 9


async def test_cancel_missing_order_returns_not_found(
    client: AsyncClient,
    clean_db: None,
) -> None:
    response = await client.post(f"{ORDERS}/{uuid.uuid4()}/cancel")

    assert response.status_code == 404
    assert response.json() == {"detail": "order not found"}
