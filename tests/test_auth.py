import pytest

from framework.api_client import APIClient
from framework.assertions import expect

pytestmark = pytest.mark.auth


@pytest.mark.smoke
@pytest.mark.contract
def test_login_with_valid_credentials_returns_token(auth_api, config):
    response = auth_api.login(config.username, config.password)
    expect(response).status(200).is_json().json_schema("login").field("token_type", "Bearer")


def test_each_login_issues_a_new_token(auth_api, config):
    first = auth_api.login(config.username, config.password).json()["access_token"]
    second = auth_api.login(config.username, config.password).json()["access_token"]
    assert first != second


def test_token_grants_access_to_me(auth_client):
    response = auth_client.get("/auth/me")
    expect(response).status(200).json_schema("user").field("role", "admin")


@pytest.mark.negative
@pytest.mark.parametrize(
    "username, password",
    [("admin", "wrong-password"), ("nobody", "admin123"), ("ADMIN", "admin123")],
    ids=["wrong-password", "unknown-user", "username-is-case-sensitive"],
)
def test_login_with_invalid_credentials_is_rejected(auth_api, username, password):
    response = auth_api.login(username, password)
    expect(response).status(401).json_schema("error").error_code("INVALID_CREDENTIALS")
    assert "access_token" not in response.text


@pytest.mark.negative
@pytest.mark.parametrize(
    "username, password, missing",
    [(None, "admin123", "username"), ("admin", None, "password"), (None, None, "username")],
    ids=["no-username", "no-password", "no-credentials"],
)
def test_login_with_missing_fields_is_400(auth_api, username, password, missing):
    response = auth_api.login(username, password)
    expect(response).status(400).json_schema("error").error_code("VALIDATION_ERROR")
    assert f"{missing} is required" in response.json()["error"]["details"]


@pytest.mark.negative
def test_login_with_malformed_json_is_400(api_client):
    response = api_client.post("/auth/login", data="{not json", headers={"Content-Type": "application/json"})
    expect(response).status(400).error_code("INVALID_JSON")


@pytest.mark.negative
@pytest.mark.parametrize(
    "header",
    [None, "Bearer not-a-real-token", "Basic YWRtaW46YWRtaW4xMjM=", "Bearer "],
    ids=["no-header", "invalid-token", "wrong-scheme", "empty-token"],
)
def test_protected_endpoint_rejects_bad_auth(config, header):
    client = APIClient(config.base_url, timeout=config.timeout)
    headers = {"Authorization": header} if header else {}
    response = client.get("/users", headers=headers)
    expect(response).status(401).json_schema("error").error_code("UNAUTHORIZED")
    client.close()
