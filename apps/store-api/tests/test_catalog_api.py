import uuid
from urllib.parse import parse_qs, urlparse

import pytest
from httpx import AsyncClient

API = "/api/v1/items"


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
        API,
        json={"name": name, "price": price, "stock": stock},
    )
    assert response.status_code == 201
    return response.json()


def _query(url: str) -> dict[str, list[str]]:
    return parse_qs(urlparse(url).query)


async def test_create_item(client: AsyncClient, clean_db: None) -> None:
    response = await client.post(
        API,
        json={"name": "Coke 1L", "price": "65.00", "stock": 10},
    )

    assert response.status_code == 201
    body = response.json()
    assert uuid.UUID(body["id"])
    assert body["name"] == "Coke 1L"
    assert body["price"] == "65.00"
    assert body["stock"] == 10
    assert body["status"] == "active"

    fetched = await client.get(f"{API}/{body['id']}")
    assert fetched.status_code == 200
    assert fetched.json() == body


async def test_create_item_defaults_stock_to_zero(
    client: AsyncClient,
    clean_db: None,
) -> None:
    response = await client.post(
        API,
        json={"name": "Coke 1L", "price": "65.00"},
    )

    assert response.status_code == 201
    assert response.json()["stock"] == 0


async def test_create_item_validation_errors(
    client: AsyncClient,
    clean_db: None,
) -> None:
    invalid_payloads = [
        {"name": "", "price": "65.00", "stock": 1},
        {"name": "Coke", "price": "-1.00", "stock": 1},
        {"name": "Coke", "price": "65.00", "stock": -1},
        {"name": "Coke", "price": "1.234", "stock": 1},
    ]

    for payload in invalid_payloads:
        response = await client.post(API, json=payload)
        assert response.status_code == 422, payload


async def test_list_items_paginates_with_meta_and_links(
    client: AsyncClient,
    clean_db: None,
) -> None:
    for name in ("Coke", "Milk", "Bread"):
        await _create_item(client, name=name)

    first_page = await client.get(
        API,
        params={"page": 1, "per_page": 2},
    )

    assert first_page.status_code == 200
    body = first_page.json()
    assert [item["name"] for item in body["data"]] == ["Bread", "Coke"]
    assert body["meta"] == {
        "total": 3,
        "page": 1,
        "per_page": 2,
        "total_pages": 2,
    }
    assert body["links"]["prev"] is None
    assert _query(body["links"]["self"]) == {
        "page": ["1"],
        "per_page": ["2"],
    }
    assert _query(body["links"]["first"])["page"] == ["1"]
    assert _query(body["links"]["last"])["page"] == ["2"]
    assert _query(body["links"]["next"]) == {
        "page": ["2"],
        "per_page": ["2"],
    }

    second_page = await client.get(
        API,
        params={"page": 2, "per_page": 2},
    )

    assert second_page.status_code == 200
    body = second_page.json()
    assert [item["name"] for item in body["data"]] == ["Milk"]
    assert body["meta"]["page"] == 2
    assert body["links"]["next"] is None
    assert _query(body["links"]["prev"]) == {
        "page": ["1"],
        "per_page": ["2"],
    }


async def test_list_items_empty_collection(
    client: AsyncClient,
    clean_db: None,
) -> None:
    response = await client.get(API)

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
    assert _query(body["links"]["last"])["page"] == ["1"]


async def test_list_items_excludes_archived(
    client: AsyncClient,
    clean_db: None,
) -> None:
    active = await _create_item(client, name="Active")
    archived = await _create_item(client, name="Archived")
    await client.post(f"{API}/{archived['id']}/archive")

    response = await client.get(API)

    assert response.status_code == 200
    body = response.json()
    assert [item["id"] for item in body["data"]] == [active["id"]]
    assert body["meta"]["total"] == 1


async def test_list_items_rejects_invalid_pagination(
    client: AsyncClient,
    clean_db: None,
) -> None:
    assert (await client.get(API, params={"page": 0})).status_code == 422
    assert (await client.get(API, params={"per_page": 0})).status_code == 422
    assert (await client.get(API, params={"per_page": 101})).status_code == 422
    assert (
        await client.get(API, params={"q": "x" * 101})
    ).status_code == 422


async def test_list_items_searches_name_case_insensitively(
    client: AsyncClient,
    clean_db: None,
) -> None:
    await _create_item(client, name="Coke 1L")
    await _create_item(client, name="Milk")
    await _create_item(client, name="Coke Zero")

    response = await client.get(API, params={"q": "  cOkE "})

    assert response.status_code == 200
    body = response.json()
    assert [item["name"] for item in body["data"]] == ["Coke 1L", "Coke Zero"]
    assert body["meta"]["total"] == 2
    assert _query(body["links"]["self"])["q"] == ["  cOkE "]


async def test_list_items_search_excludes_archived(
    client: AsyncClient,
    clean_db: None,
) -> None:
    active = await _create_item(client, name="Coke Active")
    archived = await _create_item(client, name="Coke Archived")
    await client.post(f"{API}/{archived['id']}/archive")

    response = await client.get(API, params={"q": "coke"})

    assert response.status_code == 200
    body = response.json()
    assert [item["id"] for item in body["data"]] == [active["id"]]
    assert body["meta"]["total"] == 1


async def test_list_items_search_escapes_wildcards(
    client: AsyncClient,
    clean_db: None,
) -> None:
    await _create_item(client, name="100% Juice")
    await _create_item(client, name="100 Juice")
    await _create_item(client, name="A_B")
    await _create_item(client, name="AXB")

    percent = await client.get(API, params={"q": "100%"})
    underscore = await client.get(API, params={"q": "a_b"})

    assert percent.status_code == 200
    assert [item["name"] for item in percent.json()["data"]] == ["100% Juice"]
    assert underscore.status_code == 200
    assert [item["name"] for item in underscore.json()["data"]] == ["A_B"]


async def test_list_items_blank_search_is_ignored(
    client: AsyncClient,
    clean_db: None,
) -> None:
    await _create_item(client, name="Coke")
    await _create_item(client, name="Milk")

    response = await client.get(API, params={"q": "   "})

    assert response.status_code == 200
    assert [item["name"] for item in response.json()["data"]] == [
        "Coke",
        "Milk",
    ]


async def test_get_item_not_found(
    client: AsyncClient,
    clean_db: None,
) -> None:
    response = await client.get(f"{API}/{uuid.uuid4()}")

    assert response.status_code == 404
    assert response.json() == {"detail": "item not found"}


async def test_get_item_rejects_invalid_uuid(
    client: AsyncClient,
    clean_db: None,
) -> None:
    response = await client.get(f"{API}/not-a-uuid")

    assert response.status_code == 422


async def test_get_archived_item_returns_not_found(
    client: AsyncClient,
    clean_db: None,
) -> None:
    item = await _create_item(client)
    await client.post(f"{API}/{item['id']}/archive")

    response = await client.get(f"{API}/{item['id']}")

    assert response.status_code == 404
    assert response.json() == {"detail": "item not found"}


async def test_update_item_partial_fields(
    client: AsyncClient,
    clean_db: None,
) -> None:
    item = await _create_item(client, name="Coke", price="65.00", stock=10)

    response = await client.patch(
        f"{API}/{item['id']}",
        json={"name": "Coke Zero", "price": "70.50"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Coke Zero"
    assert body["price"] == "70.50"
    assert body["stock"] == 10
    assert body["status"] == "active"


async def test_update_item_not_found(
    client: AsyncClient,
    clean_db: None,
) -> None:
    response = await client.patch(
        f"{API}/{uuid.uuid4()}",
        json={"name": "Coke"},
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "item not found"}


async def test_update_archived_item_conflict(
    client: AsyncClient,
    clean_db: None,
) -> None:
    item = await _create_item(client)
    await client.post(f"{API}/{item['id']}/archive")

    response = await client.patch(
        f"{API}/{item['id']}",
        json={"name": "New Name"},
    )

    assert response.status_code == 409
    assert response.json() == {"detail": "item is archived"}


async def test_archive_item_is_idempotent(
    client: AsyncClient,
    clean_db: None,
) -> None:
    item = await _create_item(client)

    first = await client.post(f"{API}/{item['id']}/archive")
    second = await client.post(f"{API}/{item['id']}/archive")

    assert first.status_code == 200
    assert first.json()["status"] == "archived"
    assert second.status_code == 200
    assert second.json()["status"] == "archived"
    assert second.json()["id"] == item["id"]


async def test_archive_item_not_found(
    client: AsyncClient,
    clean_db: None,
) -> None:
    response = await client.post(f"{API}/{uuid.uuid4()}/archive")

    assert response.status_code == 404
    assert response.json() == {"detail": "item not found"}
