from httpx import AsyncClient

ITEMS = "/api/v1/items"
ORDERS = "/api/v1/orders"
DASHBOARD = "/api/v1/dashboard/summary"


async def _create_item(
    client: AsyncClient,
    headers: dict[str, str],
    *,
    name: str,
    price: str = "50.00",
    stock: int = 10,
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


async def test_dashboard_requires_owner(
    client: AsyncClient,
    clean_db: None,
) -> None:
    anonymous = await client.get(DASHBOARD)
    assert anonymous.status_code == 401


async def test_dashboard_forbids_staff(
    client: AsyncClient,
    staff_headers: dict[str, str],
) -> None:
    response = await client.get(DASHBOARD, headers=staff_headers)

    assert response.status_code == 403
    assert response.json() == {"detail": "forbidden"}


async def test_dashboard_summary_empty_database(
    client: AsyncClient,
    owner_headers: dict[str, str],
) -> None:
    response = await client.get(DASHBOARD, headers=owner_headers)

    assert response.status_code == 200
    assert response.json() == {
        "revenue": "0.00",
        "orders": {
            "total": 0,
            "pending": 0,
            "paid": 0,
            "cancelled": 0,
        },
        "items": {"active": 0, "out_of_stock": 0},
        "low_stock": {"threshold": 5, "count": 0, "items": []},
    }


async def test_dashboard_summary_aggregates_metrics(
    client: AsyncClient,
    owner_headers: dict[str, str],
) -> None:
    coke = await _create_item(
        client,
        owner_headers,
        name="Coke",
        price="65.00",
        stock=10,
    )
    milk = await _create_item(
        client,
        owner_headers,
        name="Milk",
        price="30.00",
        stock=2,
    )
    bread = await _create_item(
        client,
        owner_headers,
        name="Bread",
        price="20.00",
        stock=0,
    )
    archived = await _create_item(
        client,
        owner_headers,
        name="Archived",
        price="10.00",
        stock=1,
    )
    archive_response = await client.post(
        f"{ITEMS}/{archived['id']}/archive",
        headers=owner_headers,
    )
    assert archive_response.status_code == 200

    paid_coke = await _create_order(client, coke["id"], quantity=1)
    paid_milk = await _create_order(client, milk["id"], quantity=2)
    pending_coke = await _create_order(client, coke["id"], quantity=1)
    cancelled_coke = await _create_order(client, coke["id"], quantity=1)

    for order in (paid_coke, paid_milk):
        response = await client.post(
            f"{ORDERS}/{order['id']}/pay",
            headers=owner_headers,
        )
        assert response.status_code == 200
    response = await client.post(
        f"{ORDERS}/{cancelled_coke['id']}/cancel",
        headers=owner_headers,
    )
    assert response.status_code == 200

    response = await client.get(DASHBOARD, headers=owner_headers)

    assert response.status_code == 200
    body = response.json()
    assert body["revenue"] == "125.00"
    assert body["orders"] == {
        "total": 4,
        "pending": 1,
        "paid": 2,
        "cancelled": 1,
    }
    assert body["items"] == {"active": 3, "out_of_stock": 2}
    assert body["low_stock"] == {
        "threshold": 5,
        "count": 2,
        "items": [
            {
                "id": bread["id"],
                "name": "Bread",
                "price": "20.00",
                "stock": 0,
            },
            {
                "id": milk["id"],
                "name": "Milk",
                "price": "30.00",
                "stock": 0,
            },
        ],
    }
    assert body["low_stock"]["items"][0]["id"] != archived["id"]


async def test_dashboard_summary_respects_threshold(
    client: AsyncClient,
    owner_headers: dict[str, str],
) -> None:
    await _create_item(client, owner_headers, name="Coke", stock=8)
    await _create_item(client, owner_headers, name="Milk", stock=0)

    zero = await client.get(
        DASHBOARD,
        headers=owner_headers,
        params={"threshold": 0},
    )
    eight = await client.get(
        DASHBOARD,
        headers=owner_headers,
        params={"threshold": 8},
    )

    assert zero.status_code == 200
    zero_body = zero.json()
    assert zero_body["low_stock"]["threshold"] == 0
    assert zero_body["low_stock"]["count"] == 1
    assert [item["name"] for item in zero_body["low_stock"]["items"]] == [
        "Milk",
    ]

    assert eight.status_code == 200
    eight_body = eight.json()
    assert eight_body["low_stock"]["threshold"] == 8
    assert eight_body["low_stock"]["count"] == 2
    assert [item["name"] for item in eight_body["low_stock"]["items"]] == [
        "Milk",
        "Coke",
    ]


async def test_dashboard_summary_caps_low_stock_items(
    client: AsyncClient,
    owner_headers: dict[str, str],
) -> None:
    for index in range(12):
        await _create_item(
            client,
            owner_headers,
            name=f"Item {index:02d}",
            stock=1,
        )

    response = await client.get(
        DASHBOARD,
        headers=owner_headers,
        params={"threshold": 5},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["low_stock"]["count"] == 12
    assert len(body["low_stock"]["items"]) == 10


async def test_dashboard_rejects_invalid_threshold(
    client: AsyncClient,
    owner_headers: dict[str, str],
) -> None:
    response = await client.get(
        DASHBOARD,
        headers=owner_headers,
        params={"threshold": -1},
    )

    assert response.status_code == 422
