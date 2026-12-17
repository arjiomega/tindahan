from urllib.parse import parse_qs, urlparse

from httpx import AsyncClient

ITEMS = "/api/v1/items"
ORDERS = "/api/v1/orders"


def _query(url: str) -> dict[str, list[str]]:
    return parse_qs(urlparse(url).query)


async def _create_item(
    client: AsyncClient,
    headers: dict[str, str],
    *,
    name: str = "Coke 1L",
    price: str = "65.00",
    stock: int = 20,
) -> dict:
    response = await client.post(
        ITEMS,
        headers=headers,
        json={"name": name, "price": price, "stock": stock},
    )
    assert response.status_code == 201
    return response.json()


async def _create_order(
    client: AsyncClient,
    item_id: str,
    *,
    quantity: int = 1,
) -> dict:
    response = await client.post(
        ORDERS,
        json={"items": [{"item_id": item_id, "quantity": quantity}]},
    )
    assert response.status_code == 201
    return response.json()


async def test_list_orders_requires_owner(
    client: AsyncClient,
    clean_db: None,
) -> None:
    anonymous = await client.get(ORDERS)
    assert anonymous.status_code == 401


async def test_list_orders_forbids_staff(
    client: AsyncClient,
    staff_headers: dict[str, str],
) -> None:
    response = await client.get(ORDERS, headers=staff_headers)

    assert response.status_code == 403
    assert response.json() == {"detail": "forbidden"}


async def test_list_orders_empty_collection(
    client: AsyncClient,
    owner_headers: dict[str, str],
) -> None:
    response = await client.get(ORDERS, headers=owner_headers)

    assert response.status_code == 200
    body = response.json()
    assert body["data"] == []
    assert body["meta"] == {
        "total": 0,
        "page": 1,
        "per_page": 20,
        "total_pages": 0,
    }
    assert body["links"]["prev"] is None
    assert body["links"]["next"] is None


async def test_list_orders_returns_all_orders_newest_first(
    client: AsyncClient,
    owner_headers: dict[str, str],
) -> None:
    item = await _create_item(client, owner_headers)
    paid = await _create_order(client, item["id"])
    cancelled = await _create_order(client, item["id"])
    pending = await _create_order(client, item["id"])

    pay_response = await client.post(
        f"{ORDERS}/{paid['id']}/pay",
        headers=owner_headers,
    )
    assert pay_response.status_code == 200
    cancel_response = await client.post(
        f"{ORDERS}/{cancelled['id']}/cancel",
        headers=owner_headers,
    )
    assert cancel_response.status_code == 200

    response = await client.get(ORDERS, headers=owner_headers)

    assert response.status_code == 200
    body = response.json()
    expected_ids = sorted(
        [paid["id"], cancelled["id"], pending["id"]],
        reverse=True,
    )
    assert [order["id"] for order in body["data"]] == expected_ids
    assert body["meta"]["total"] == 3
    by_id = {order["id"]: order for order in body["data"]}
    assert by_id[paid["id"]]["status"] == "paid"
    assert by_id[cancelled["id"]]["status"] == "cancelled"
    assert by_id[pending["id"]]["status"] == "pending"


async def test_list_orders_filters_by_status(
    client: AsyncClient,
    owner_headers: dict[str, str],
) -> None:
    item = await _create_item(client, owner_headers)
    pending = await _create_order(client, item["id"])
    paid = await _create_order(client, item["id"])
    await client.post(f"{ORDERS}/{paid['id']}/pay", headers=owner_headers)

    response = await client.get(
        ORDERS,
        headers=owner_headers,
        params={"status": "pending"},
    )

    assert response.status_code == 200
    body = response.json()
    assert [order["id"] for order in body["data"]] == [pending["id"]]
    assert body["meta"]["total"] == 1
    assert _query(body["links"]["self"])["status"] == ["pending"]


async def test_list_orders_paginates(
    client: AsyncClient,
    owner_headers: dict[str, str],
) -> None:
    item = await _create_item(client, owner_headers)
    for _ in range(3):
        await _create_order(client, item["id"])

    response = await client.get(
        ORDERS,
        headers=owner_headers,
        params={"page": 1, "per_page": 2},
    )

    assert response.status_code == 200
    body = response.json()
    assert len(body["data"]) == 2
    assert body["meta"] == {
        "total": 3,
        "page": 1,
        "per_page": 2,
        "total_pages": 2,
    }
    assert body["links"]["next"] is not None
    assert body["links"]["prev"] is None


async def test_list_orders_validation_errors(
    client: AsyncClient,
    owner_headers: dict[str, str],
) -> None:
    cases = [
        {"status": "unknown"},
        {"page": 0},
        {"per_page": 0},
        {"per_page": 101},
    ]

    for params in cases:
        response = await client.get(
            ORDERS,
            headers=owner_headers,
            params=params,
        )
        assert response.status_code == 422, params
