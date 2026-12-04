import pytest

from framework.assertions import expect
from framework.data_factory import build_order

pytestmark = pytest.mark.orders


@pytest.fixture
def order(orders_api, created_user, created_product):
    response = orders_api.create(build_order(created_user["id"], [(created_product["id"], 2)]))
    assert response.status_code == 201, response.text
    return response.json()


@pytest.mark.smoke
@pytest.mark.contract
def test_create_order(orders_api, created_user, created_product):
    response = orders_api.create(build_order(created_user["id"], [(created_product["id"], 3)]))
    expect(response).status(201).json_schema("order").field("status", "created").field("user_id", created_user["id"])


@pytest.mark.regression
def test_order_total_is_calculated(orders_api, products_api, created_user, created_product):
    second = products_api.create({"name": "Second", "price": 2.5, "category": "toys", "stock": 10}).json()
    try:
        response = orders_api.create(
            build_order(created_user["id"], [(created_product["id"], 2), (second["id"], 4)])
        )
        # created_product price is 10.0 -> 2*10 + 4*2.5 = 30.0
        expect(response).status(201).field("total", 30.0).length("items", 2)
        lines = {line["product_id"]: line for line in response.json()["items"]}
        assert lines[created_product["id"]]["line_total"] == 20.0
        assert lines[second["id"]]["line_total"] == 10.0
    finally:
        products_api.delete(second["id"])


@pytest.mark.regression
def test_order_reduces_stock(orders_api, products_api, created_user, created_product):
    orders_api.create(build_order(created_user["id"], [(created_product["id"], 5)]))
    expect(products_api.get(created_product["id"])).field("stock", created_product["stock"] - 5)


@pytest.mark.regression
def test_repeated_product_lines_are_merged(orders_api, created_user, created_product):
    response = orders_api.create(
        build_order(created_user["id"], [(created_product["id"], 1), (created_product["id"], 2)])
    )
    expect(response).status(201).length("items", 1).field("items.0.quantity", 3)


@pytest.mark.regression
def test_order_for_entire_stock_is_allowed(orders_api, products_api, created_user, created_product):
    response = orders_api.create(build_order(created_user["id"], [(created_product["id"], created_product["stock"])]))
    expect(response).status(201)
    expect(products_api.get(created_product["id"])).field("stock", 0)


@pytest.mark.negative
def test_order_over_stock_is_409_and_stock_unchanged(orders_api, products_api, created_user, created_product):
    too_many = created_product["stock"] + 1
    response = orders_api.create(build_order(created_user["id"], [(created_product["id"], too_many)]))
    expect(response).status(409).error_code("INSUFFICIENT_STOCK")
    expect(products_api.get(created_product["id"])).field("stock", created_product["stock"])


@pytest.mark.negative
def test_failed_multi_line_order_changes_no_stock(orders_api, products_api, created_user, created_product):
    """If one line fails, no line may be applied (all-or-nothing)."""
    scarce = products_api.create({"name": "Scarce", "price": 1.0, "category": "home", "stock": 1}).json()
    try:
        response = orders_api.create(
            build_order(created_user["id"], [(created_product["id"], 1), (scarce["id"], 2)])
        )
        expect(response).status(409)
        expect(products_api.get(created_product["id"])).field("stock", created_product["stock"])
    finally:
        products_api.delete(scarce["id"])


@pytest.mark.negative
@pytest.mark.parametrize(
    "body, detail",
    [
        ({"items": [{"product_id": 1, "quantity": 1}]}, "user_id must be an integer"),
        ({"user_id": 1, "items": []}, "items must be a non-empty list"),
        ({"user_id": 1}, "items must be a non-empty list"),
        ({"user_id": 1, "items": [{"product_id": 1, "quantity": 0}]}, "items[0].quantity must be an integer >= 1"),
        ({"user_id": 1, "items": [{"product_id": "1", "quantity": 1}]}, "items[0].product_id must be an integer"),
        ({"user_id": "1", "items": [{"product_id": 1, "quantity": 1}]}, "user_id must be an integer"),
    ],
    ids=["no-user", "empty-items", "no-items", "zero-quantity", "string-product-id", "string-user-id"],
)
def test_create_order_validation(orders_api, body, detail):
    response = orders_api.create(body)
    expect(response).status(400).json_schema("error").error_code("VALIDATION_ERROR")
    assert detail in response.json()["error"]["details"]


@pytest.mark.negative
def test_order_for_unknown_user_is_404(orders_api, created_product):
    expect(orders_api.create(build_order(999999, [(created_product["id"], 1)]))).status(404)


@pytest.mark.negative
def test_order_for_unknown_product_is_404(orders_api, created_user):
    expect(orders_api.create(build_order(created_user["id"], [(999999, 1)]))).status(404)


@pytest.mark.negative
def test_orders_require_auth(api_client):
    expect(api_client.get("/orders")).status(401)


@pytest.mark.regression
@pytest.mark.contract
def test_get_order(orders_api, order):
    expect(orders_api.get(order["id"])).status(200).json_schema("order").contains(order)


@pytest.mark.regression
def test_list_orders_filtered_by_user(orders_api, order):
    response = orders_api.list(user_id=order["user_id"])
    expect(response).status(200).json_schema("order_list").length("data", 1).field("data.0.id", order["id"])


@pytest.mark.negative
def test_get_missing_order_is_404(orders_api):
    expect(orders_api.get(999999)).status(404).error_code("NOT_FOUND")


@pytest.mark.regression
def test_cancel_order_restores_stock(orders_api, products_api, order, created_product):
    expect(orders_api.cancel(order["id"])).status(200).field("status", "cancelled")
    expect(products_api.get(created_product["id"])).field("stock", created_product["stock"])


@pytest.mark.negative
def test_cancel_twice_is_409(orders_api, order):
    orders_api.cancel(order["id"])
    expect(orders_api.cancel(order["id"])).status(409).error_code("CONFLICT")
