"""End-to-end business flows that chain several endpoints together."""

import pytest

from framework.assertions import expect
from framework.data_factory import build_order, build_product, build_user

pytestmark = pytest.mark.e2e


def test_customer_purchase_lifecycle(users_api, products_api, orders_api):
    # 1. A new customer signs up
    user = expect(users_api.create(build_user())).status(201).json
    # 2. A product is listed with known stock
    product = expect(products_api.create(build_product(price=12.5, stock=10))).status(201).json
    try:
        # 3. The customer orders 4 units
        order = expect(orders_api.create(build_order(user["id"], [(product["id"], 4)]))).status(201).json
        assert order["total"] == 50.0
        expect(products_api.get(product["id"])).field("stock", 6)

        # 4. The order shows up in the customer's history
        history = orders_api.list(user_id=user["id"]).json()
        assert [o["id"] for o in history["data"]] == [order["id"]]

        # 5. The customer cancels, stock returns
        expect(orders_api.cancel(order["id"])).status(200).field("status", "cancelled")
        expect(products_api.get(product["id"])).field("stock", 10)
    finally:
        users_api.delete(user["id"])
        products_api.delete(product["id"])


def test_stock_runs_out_across_customers(users_api, products_api, orders_api):
    buyer_a = users_api.create(build_user()).json()
    buyer_b = users_api.create(build_user()).json()
    product = products_api.create(build_product(stock=3)).json()
    try:
        expect(orders_api.create(build_order(buyer_a["id"], [(product["id"], 2)]))).status(201)
        expect(orders_api.create(build_order(buyer_b["id"], [(product["id"], 2)]))).status(409)
        expect(orders_api.create(build_order(buyer_b["id"], [(product["id"], 1)]))).status(201)
        expect(products_api.get(product["id"])).field("stock", 0)
    finally:
        for uid in (buyer_a["id"], buyer_b["id"]):
            users_api.delete(uid)
        products_api.delete(product["id"])


def test_admin_manages_catalog(products_api, public_products_api):
    product = expect(products_api.create(build_product(category="books"))).status(201).json
    # Visible publicly and in its category
    expect(public_products_api.get(product["id"])).status(200)
    in_books = public_products_api.list(category="books", limit=100).json()["data"]
    assert product["id"] in [p["id"] for p in in_books]
    # Price change is visible publicly
    products_api.patch(product["id"], {"price": 1.99})
    expect(public_products_api.get(product["id"])).field("price", 1.99)
    # Removed from the catalog
    expect(products_api.delete(product["id"])).status(204)
    expect(public_products_api.get(product["id"])).status(404)
