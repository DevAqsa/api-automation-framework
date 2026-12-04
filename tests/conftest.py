"""Shared fixtures: config, demo server, clients, service objects and test-data setup/teardown."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest

from framework.api_client import APIClient
from framework.config import Config, load_config
from framework.data_factory import build_product, build_user
from framework.services import AuthAPI, OrdersAPI, ProductsAPI, UsersAPI


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption("--env", default=None, help="Environment from config/environments.json (default: API_ENV or local)")


def pytest_report_header(config: pytest.Config) -> str:
    return f"api env: {config.getoption('--env') or 'API_ENV/local'}"


# ---------------------------------------------------------------- environment
@pytest.fixture(scope="session")
def config(request: pytest.FixtureRequest) -> Iterator[Config]:
    cfg = load_config(request.config.getoption("--env"))
    server = None
    if cfg.start_mock_server:
        from mock_server.demo_api import start_in_background

        server = start_in_background()
        cfg = cfg.with_port(server.server_port)
    yield cfg
    if server:
        server.shutdown()
        server.server_close()


def _client(cfg: Config) -> APIClient:
    return APIClient(cfg.base_url, timeout=cfg.timeout, retries=cfg.retries, verify_ssl=cfg.verify_ssl)


@pytest.fixture(scope="session")
def api_client(config: Config) -> Iterator[APIClient]:
    """Client with no credentials: for public endpoints and auth-failure tests."""
    client = _client(config)
    yield client
    client.close()


@pytest.fixture(scope="session")
def auth_token(config: Config, api_client: APIClient) -> str:
    return AuthAPI(api_client).get_token(config.username, config.password)


@pytest.fixture(scope="session")
def auth_client(config: Config, auth_token: str) -> Iterator[APIClient]:
    """Client that sends the bearer token on every request."""
    client = _client(config)
    client.set_token(auth_token)
    yield client
    client.close()


# ---------------------------------------------------------------- services
@pytest.fixture(scope="session")
def auth_api(api_client: APIClient) -> AuthAPI:
    return AuthAPI(api_client)


@pytest.fixture(scope="session")
def users_api(auth_client: APIClient) -> UsersAPI:
    return UsersAPI(auth_client)


@pytest.fixture(scope="session")
def products_api(auth_client: APIClient) -> ProductsAPI:
    return ProductsAPI(auth_client)


@pytest.fixture(scope="session")
def public_products_api(api_client: APIClient) -> ProductsAPI:
    return ProductsAPI(api_client)


@pytest.fixture(scope="session")
def orders_api(auth_client: APIClient) -> OrdersAPI:
    return OrdersAPI(auth_client)


# ---------------------------------------------------------------- test data (created + cleaned up)
@pytest.fixture
def created_user(users_api: UsersAPI) -> Iterator[dict[str, Any]]:
    response = users_api.create(build_user())
    assert response.status_code == 201, response.text
    user = response.json()
    yield user
    users_api.delete(user["id"])  # 404 is fine if the test already deleted it


@pytest.fixture
def created_product(products_api: ProductsAPI) -> Iterator[dict[str, Any]]:
    response = products_api.create(build_product(stock=20, price=10.0))
    assert response.status_code == 201, response.text
    product = response.json()
    yield product
    products_api.delete(product["id"])


@pytest.fixture(scope="session")
def sla_ms(config: Config) -> int:
    return config.sla_ms
