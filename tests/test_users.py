import pytest

from framework.assertions import expect
from framework.data_factory import build_user, load_test_data

pytestmark = pytest.mark.users


# ---------------------------------------------------------------- read
@pytest.mark.smoke
@pytest.mark.contract
def test_list_users(users_api):
    response = users_api.list()
    expect(response).status(200).json_schema("user_list").field("page", 1).field("limit", 10)
    assert response.json()["total"] >= len(response.json()["data"])


@pytest.mark.regression
def test_list_users_pagination(users_api):
    for _ in range(3):  # make sure there are enough rows to page through
        users_api.create(build_user())
    page1 = users_api.list(page=1, limit=2).json()
    page2 = users_api.list(page=2, limit=2).json()
    assert len(page1["data"]) == 2 and len(page2["data"]) >= 1
    ids1 = {u["id"] for u in page1["data"]}
    ids2 = {u["id"] for u in page2["data"]}
    assert ids1.isdisjoint(ids2), "pages must not overlap"


@pytest.mark.regression
def test_page_beyond_total_is_empty(users_api):
    response = users_api.list(page=9999, limit=10)
    expect(response).status(200).length("data", 0)


@pytest.mark.negative
@pytest.mark.parametrize("params", [{"page": 0}, {"limit": 0}, {"limit": 101}, {"page": "abc"}],
                         ids=["page-0", "limit-0", "limit-101", "page-not-int"])
def test_invalid_pagination_is_400(users_api, params):
    expect(users_api.list(**params)).status(400).error_code("VALIDATION_ERROR")


@pytest.mark.smoke
@pytest.mark.contract
def test_get_user_by_id(users_api, created_user):
    response = users_api.get(created_user["id"])
    expect(response).status(200).json_schema("user").contains(created_user)


@pytest.mark.negative
def test_get_missing_user_is_404(users_api):
    expect(users_api.get(999999)).status(404).json_schema("error").error_code("NOT_FOUND")


@pytest.mark.negative
def test_get_user_with_non_numeric_id_is_400(users_api):
    expect(users_api.get("abc")).status(400).error_code("VALIDATION_ERROR")


# ---------------------------------------------------------------- create
@pytest.mark.smoke
def test_create_user(users_api):
    payload = build_user(role="admin")
    response = users_api.create(payload)
    expect(response).status(201).json_schema("user").contains(payload)
    users_api.delete(response.json()["id"])


@pytest.mark.regression
def test_create_user_defaults_role_to_customer(users_api):
    payload = build_user()
    payload.pop("role")
    response = users_api.create(payload)
    expect(response).status(201).field("role", "customer")
    users_api.delete(response.json()["id"])


@pytest.mark.regression
def test_created_user_is_readable(users_api, created_user):
    expect(users_api.get(created_user["id"])).status(200).field("email", created_user["email"])


@pytest.mark.negative
@pytest.mark.parametrize("case", load_test_data("invalid_users"), ids=lambda c: c["id"])
def test_create_user_validation(users_api, case):
    response = users_api.create(case["payload"])
    expect(response).status(400).json_schema("error").error_code("VALIDATION_ERROR")
    assert case["detail"] in response.json()["error"]["details"]


@pytest.mark.negative
def test_create_user_name_over_100_chars_is_400(users_api):
    response = users_api.create(build_user(name="x" * 101))
    expect(response).status(400)
    assert "name must be at most 100 characters" in response.json()["error"]["details"]


@pytest.mark.regression
def test_create_user_name_exactly_100_chars_is_accepted(users_api):
    response = users_api.create(build_user(name="x" * 100))
    expect(response).status(201)
    users_api.delete(response.json()["id"])


@pytest.mark.negative
@pytest.mark.parametrize("body", [[], "text", 42], ids=["array", "string", "number"])
def test_create_user_with_non_object_body_is_400(users_api, body):
    expect(users_api.create(body)).status(400).error_code("VALIDATION_ERROR")


@pytest.mark.negative
def test_duplicate_email_is_409(users_api, created_user):
    response = users_api.create(build_user(email=created_user["email"].upper()))
    expect(response).status(409).error_code("CONFLICT")


# ---------------------------------------------------------------- update
@pytest.mark.regression
def test_put_replaces_user(users_api, created_user):
    payload = build_user(role="admin")
    response = users_api.update(created_user["id"], payload)
    expect(response).status(200).json_schema("user").contains(payload).field("id", created_user["id"])


@pytest.mark.regression
def test_put_without_role_resets_to_customer(users_api, created_user):
    users_api.patch(created_user["id"], {"role": "admin"})
    payload = build_user()
    payload.pop("role")
    expect(users_api.update(created_user["id"], payload)).status(200).field("role", "customer")


@pytest.mark.negative
def test_put_requires_all_fields(users_api, created_user):
    response = users_api.update(created_user["id"], {"name": "Only Name"})
    expect(response).status(400).error_code("VALIDATION_ERROR")


@pytest.mark.regression
def test_patch_updates_only_given_fields(users_api, created_user):
    response = users_api.patch(created_user["id"], {"name": "Patched Name"})
    expect(response).status(200).field("name", "Patched Name").field("email", created_user["email"])
    # The change must be persisted, not only echoed back.
    expect(users_api.get(created_user["id"])).field("name", "Patched Name")


@pytest.mark.negative
def test_patch_with_empty_body_is_400(users_api, created_user):
    expect(users_api.patch(created_user["id"], {})).status(400).error_code("VALIDATION_ERROR")


@pytest.mark.negative
def test_patch_to_existing_email_is_409(users_api, created_user):
    other = users_api.create(build_user()).json()
    try:
        response = users_api.patch(created_user["id"], {"email": other["email"]})
        expect(response).status(409).error_code("CONFLICT")
    finally:
        users_api.delete(other["id"])


@pytest.mark.negative
def test_update_missing_user_is_404(users_api):
    expect(users_api.update(999999, build_user())).status(404).error_code("NOT_FOUND")


# ---------------------------------------------------------------- delete
@pytest.mark.smoke
def test_delete_user(users_api, created_user):
    expect(users_api.delete(created_user["id"])).status(204).empty_body()
    expect(users_api.get(created_user["id"])).status(404)


@pytest.mark.negative
def test_delete_twice_is_404(users_api, created_user):
    users_api.delete(created_user["id"])
    expect(users_api.delete(created_user["id"])).status(404)
