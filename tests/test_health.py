import pytest

from framework.assertions import expect


@pytest.mark.smoke
@pytest.mark.contract
def test_health_returns_ok(api_client, sla_ms):
    response = api_client.get("/health")
    expect(response).status(200).is_json().json_schema("health").field("status", "ok").faster_than(sla_ms)


@pytest.mark.smoke
def test_responses_carry_request_id(api_client):
    expect(api_client.get("/health")).status(200).header("X-Request-Id")


@pytest.mark.negative
def test_unknown_route_returns_404(api_client):
    response = api_client.get("/does-not-exist")
    expect(response).status(404).json_schema("error").error_code("NOT_FOUND")


@pytest.mark.negative
def test_wrong_method_returns_405(api_client):
    response = api_client.delete("/health")
    expect(response).status(405).json_schema("error").error_code("METHOD_NOT_ALLOWED")
