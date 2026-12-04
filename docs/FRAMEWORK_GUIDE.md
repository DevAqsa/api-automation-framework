# Framework Guide

## 1. Overview

The framework separates **what is tested** (tests) from **how the API is called**
(services and client) and **how results are checked** (assertions and schemas). A
test reads like a specification:

```python
def test_create_user(users_api):
    payload = build_user(role="admin")
    response = users_api.create(payload)
    expect(response).status(201).json_schema("user").contains(payload)
```

### Architecture

```
 tests/*.py ──► fixtures (tests/conftest.py)
     │              │  config, clients, services, created_user / created_product
     ▼              ▼
 services/*  ──►  APIClient  ──►  HTTP  ──►  API under test
 (endpoints)      (session,                  (bundled demo API, or any
                   auth, retry,               URL from config / env vars)
                   logging)
     │
     ▼
 expect(response)  ──►  schema_validator  ──►  schemas/*.json
```

| Layer | File(s) | Responsibility |
|---|---|---|
| Config | `framework/config.py`, `config/environments.json` | Pick the environment; env vars override file values |
| Client | `framework/api_client.py` | Base URL, bearer token, timeouts, retries on 502/503/504, timing (`response.elapsed_ms`), request/response logging with secrets masked |
| Services | `framework/services/*.py` | One class per resource; endpoint paths live only here |
| Assertions | `framework/assertions.py` | Fluent checks; failure messages include method, URL, status and body |
| Contracts | `framework/schema_validator.py`, `schemas/` | JSON Schema validation; schemas can `$ref` each other |
| Test data | `framework/data_factory.py`, `data/` | Unique valid data with overrides; JSON files for data-driven cases |
| Fixtures | `tests/conftest.py` | Start demo server, log in once per session, create + clean up data |

## 2. Setup

Requirements: Python 3.10 or newer.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m pytest
```

## 3. Configuration

Environments are defined in `config/environments.json`:

| Key | Meaning |
|---|---|
| `base_url` | API root. `{port}` is filled in automatically for the bundled demo server |
| `start_mock_server` | `true` starts the bundled demo API on a free port for the session |
| `timeout` | Seconds per request |
| `retries` | Retries for 502/503/504 and connection errors (idempotent methods only) |
| `verify_ssl` | TLS certificate verification |
| `username` / `password` | Login used by the `auth_token` fixture |
| `sla_ms` | Maximum acceptable response time used by performance tests |

Select an environment with `--env staging` or `API_ENV=staging`.

Environment variables override the file, so credentials never need to be committed:

| Variable | Overrides |
|---|---|
| `API_ENV` | environment name (default `local`) |
| `API_BASE_URL` | `base_url` (also turns off the demo server) |
| `API_USERNAME`, `API_PASSWORD` | credentials |
| `API_TIMEOUT` | `timeout` |
| `API_SLA_MS` | `sla_ms` |

To add an environment, copy the `staging` block, rename it, and set its values.

## 4. Running tests

```powershell
.\run_tests.ps1                              # everything, local demo API
.\run_tests.ps1 -Marker smoke                # smoke only
.\run_tests.ps1 -Env staging -Workers 4 -Reruns 1
```

Direct pytest equivalents: `pytest -m smoke`, `pytest --env staging -n 4 --reruns 1`.

### Markers

| Marker | Purpose |
|---|---|
| `smoke` | Fast, critical-path checks; run after every deploy |
| `regression` | Full functional behaviour |
| `negative` | Invalid input, auth failures, error handling |
| `contract` | Response schema checks |
| `performance` | Response-time SLA checks |
| `e2e` | Multi-step business flows |
| `auth`, `users`, `products`, `orders` | Filter by API area |

Markers combine: `pytest -m "orders and not negative"`. `--strict-markers` is on, so a
typo in a marker name fails the run instead of being ignored.

## 5. Writing tests

### 5.1 Use fixtures for clients and services

| Fixture | Scope | Gives you |
|---|---|---|
| `config` | session | The active `Config` (starts the demo server when configured) |
| `api_client` | session | `APIClient` **without** a token |
| `auth_client` | session | `APIClient` **with** a bearer token |
| `auth_api` | session | `AuthAPI` (unauthenticated) |
| `users_api`, `products_api`, `orders_api` | session | Authenticated service objects |
| `public_products_api` | session | `ProductsAPI` without a token |
| `created_user`, `created_product` | test | A fresh record, deleted after the test |
| `sla_ms` | session | The SLA for the active environment |

### 5.2 Assertions

All methods return the same object, so they chain:

| Method | Checks |
|---|---|
| `.status(201)` / `.status_in(200, 204)` | Status code |
| `.header("X-Request-Id")`, `.header(name, contains=...)` | Header present / contains text |
| `.is_json()` | `Content-Type` is JSON |
| `.empty_body()` | No body (e.g. 204) |
| `.json_schema("user")` | Body matches `schemas/user.json` |
| `.field("data.0.id")` | Path exists |
| `.field("role", "admin")` | Path equals value |
| `.field_absent("password")` | Path does not exist |
| `.field_matches("price", lambda p: p > 0, "positive")` | Custom predicate |
| `.contains({...})` | Every key/value is present in the body |
| `.length("data", 3)` | List length |
| `.error_code("NOT_FOUND")` | Shortcut for `error.code` |
| `.faster_than(500)` | Response time in ms |
| `.json` | Parsed body, for further work |

Paths use dots, with numbers for list positions: `items.0.quantity`.

A failure explains itself:

```
AssertionError: Expected status 201, got 400
  Request : POST http://127.0.0.1:58118/users
  Status  : 400
  Body    : {"error": {"code": "VALIDATION_ERROR", "message": "Invalid user data", "details": ["email is required"]}}
```

### 5.3 Test data

- `build_user()`, `build_product()` return valid, unique data. Pass overrides for
  specific cases: `build_user(email="bad")`, `build_product(stock=0)`.
- `build_order(user_id, [(product_id, qty), ...])` builds an order body.
- Data-driven cases live in `data/*.json` and are loaded with `load_test_data("invalid_users")`.
- Always create what a test changes and clean it up (fixtures or `try/finally`), so tests
  are independent and safe to run in parallel or in any order.

### 5.4 Adding a new endpoint: checklist

1. **Service**: add `framework/services/<name>_api.py` (subclass `BaseService`, set `path`,
   add any custom calls) and export it in `framework/services/__init__.py`.
2. **Fixture**: add a fixture in `tests/conftest.py` returning the service.
3. **Schema**: add `schemas/<name>.json` (and `<name>_list.json` if paged; reuse with `{"$ref": "<name>.json"}`).
4. **Data**: add a `build_<name>()` builder, and `data/invalid_<name>.json` for validation cases.
5. **Tests**: add `tests/test_<name>.py` with `pytestmark = pytest.mark.<name>`, then cover
   the happy path (`smoke`), contracts (`contract`), behaviour (`regression`) and errors (`negative`).
6. **Marker**: register `<name>` in `pytest.ini`.

Example service:

```python
from framework.services.base import BaseService

class ReviewsAPI(BaseService):
    path = "/reviews"

    def approve(self, review_id):
        return self.client.post(f"{self._item(review_id)}/approve")
```

`BaseService` already provides `list(**params)`, `get(id)`, `create(body)`,
`update(id, body)` (PUT), `patch(id, body)` and `delete(id)`.

## 6. Reports and logs

Each run writes:

- `reports/report.html`: a self-contained HTML report. For every failing test it shows
  the full request/response log (method, URL, params, body, status, timing, response body).
- `reports/junit.xml`: for CI dashboards (GitHub, Jenkins, Azure DevOps, GitLab).

Passwords and tokens are masked (`***`) in all logs. To see logs live in the terminal:
`pytest -o log_cli=true`.

## 7. CI/CD

`.github/workflows/api-tests.yml` runs on every push and pull request:

1. Installs Python 3.12 and the requirements.
2. Runs `pytest -n 4` against the bundled demo API.
3. Uploads `reports/` as a build artifact, even when tests fail.

It can also be started by hand (**Run workflow**) with a chosen environment and marker.
For real environments, add `API_USERNAME` and `API_PASSWORD` as repository secrets.

Other CI systems need only these two commands:

```
pip install -r requirements.txt
pytest -n 4
```

## 8. Testing a real API instead of the demo

1. Add an environment to `config/environments.json` with `"start_mock_server": false`,
   or set `API_BASE_URL`.
2. Provide credentials through `API_USERNAME` / `API_PASSWORD`.
3. Update `framework/services/` paths and `schemas/` to match your API's contract.
4. Adjust tests whose expected rules belong to the demo API (see [DEMO_API.md](DEMO_API.md)).

Tests create and delete their own data, but run write-heavy suites only against test
environments, never production.

## 9. Troubleshooting

| Symptom | Likely cause / fix |
|---|---|
| `Login failed (401)` in setup | Wrong `API_USERNAME` / `API_PASSWORD` for the environment |
| `ConnectionError` | Wrong `base_url`, VPN needed, or the service is down |
| `Unknown environment 'x'` | Name not in `config/environments.json` |
| Performance tests fail only in CI | Shared runners are slower; raise `sla_ms` for that environment or set `API_SLA_MS` |
| `'xyz' not found in markers` | Register the marker in `pytest.ini` |
| Schema failure | Message lists each violating path, e.g. `data/0/email: 'x' is not a 'email'` |
| Flaky failures against a shared environment | `--reruns 2` and check for tests sharing data |

## 10. Running the demo API by itself

```powershell
.\.venv\Scripts\python -m mock_server.demo_api --port 8000
```

Then explore it (for example `http://127.0.0.1:8000/products`) or run the suite against
it with `$env:API_BASE_URL="http://127.0.0.1:8000"`. The demo login is `admin` / `admin123`.
