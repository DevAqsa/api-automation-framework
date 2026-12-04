import pytest

from framework.assertions import expect
from framework.data_factory import build_product, load_test_data

pytestmark = pytest.mark.products


# ---------------------------------------------------------------- public read
@pytest.mark.smoke
@pytest.mark.contract
def test_list_products_is_public(public_products_api):
    expect(public_products_api.list()).status(200).json_schema("product_list")


@pytest.mark.regression
@pytest.mark.parametrize("category", ["books", "electronics", "home", "toys"])
def test_filter_products_by_category(public_products_api, category):
    response = public_products_api.list(category=category, limit=100)
    expect(response).status(200).json_schema("product_list")
    assert all(p["category"] == category for p in response.json()["data"])


@pytest.mark.negative
def test_filter_by_unknown_category_is_400(public_products_api):
    expect(public_products_api.list(category="food")).status(400).error_code("VALIDATION_ERROR")


@pytest.mark.smoke
@pytest.mark.contract
def test_get_product_is_public(public_products_api, created_product):
    response = public_products_api.get(created_product["id"])
    expect(response).status(200).json_schema("product").contains(created_product)


@pytest.mark.negative
def test_get_missing_product_is_404(public_products_api):
    expect(public_products_api.get(999999)).status(404).error_code("NOT_FOUND")


# ---------------------------------------------------------------- write (auth)
@pytest.mark.smoke
def test_create_product(products_api):
    payload = build_product()
    response = products_api.create(payload)
    expect(response).status(201).json_schema("product").contains(payload)
    products_api.delete(response.json()["id"])


@pytest.mark.regression
def test_create_product_with_zero_stock_is_allowed(products_api):
    response = products_api.create(build_product(stock=0))
    expect(response).status(201).field("stock", 0)
    products_api.delete(response.json()["id"])


@pytest.mark.negative
def test_create_product_requires_auth(public_products_api):
    expect(public_products_api.create(build_product())).status(401).error_code("UNAUTHORIZED")


@pytest.mark.negative
@pytest.mark.parametrize("case", load_test_data("invalid_products"), ids=lambda c: c["id"])
def test_create_product_validation(products_api, case):
    response = products_api.create(build_product(**case["overrides"]))
    expect(response).status(400).json_schema("error").error_code("VALIDATION_ERROR")
    assert case["detail"] in response.json()["error"]["details"]


@pytest.mark.negative
def test_create_product_missing_all_fields_lists_each(products_api):
    response = products_api.create({})
    expect(response).status(400)
    details = response.json()["error"]["details"]
    for field in ("name", "price", "category", "stock"):
        assert f"{field} is required" in details


@pytest.mark.regression
def test_put_replaces_product(products_api, created_product):
    payload = build_product()
    expect(products_api.update(created_product["id"], payload)).status(200).contains(payload)


@pytest.mark.regression
def test_patch_price(products_api, created_product):
    response = products_api.patch(created_product["id"], {"price": 99.99})
    expect(response).status(200).field("price", 99.99).field("name", created_product["name"])


@pytest.mark.negative
def test_patch_product_requires_auth(public_products_api, created_product):
    expect(public_products_api.patch(created_product["id"], {"price": 1})).status(401)


@pytest.mark.smoke
def test_delete_product(products_api, created_product):
    expect(products_api.delete(created_product["id"])).status(204).empty_body()
    expect(products_api.get(created_product["id"])).status(404)


@pytest.mark.negative
def test_delete_product_requires_auth(public_products_api, created_product):
    expect(public_products_api.delete(created_product["id"])).status(401)
