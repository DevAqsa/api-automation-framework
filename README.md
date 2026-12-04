# API Automation Framework

[![API tests](https://github.com/DevAqsa/api-automation-framework/actions/workflows/api-tests.yml/badge.svg)](https://github.com/DevAqsa/api-automation-framework/actions/workflows/api-tests.yml)

A Python + pytest framework for automated REST API testing. It ships with a complete
test suite (112 tests) and a bundled demo **Shop API**, so it runs out of the box —
offline and in CI — and can be pointed at any real environment with one variable.

| | |
|---|---|
| Language / runner | Python 3.10+ · pytest |
| HTTP | `requests` session with base URL, bearer auth, retries, timing, masked logging |
| Assertions | Fluent `expect(response)...` with self-explaining failure messages |
| Contracts | JSON Schema (draft 2020-12) files in `schemas/` |
| Data | Builders for unique data + JSON files for data-driven tests |
| Reports | HTML (`reports/report.html`) + JUnit XML (`reports/junit.xml`) |
| Scale | Parallel runs (`-n 4`), flaky-test reruns (`--reruns 2`) |
| CI | GitHub Actions workflow included |

## Quick start

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m pytest
```

Or use the runner script (it creates the virtual environment the first time):

```powershell
.\run_tests.ps1
```

Then open `reports/report.html`.

## Common commands

| Goal | Command |
|---|---|
| Full suite | `pytest` |
| Smoke only | `pytest -m smoke` |
| Negative tests for users | `pytest -m "users and negative"` |
| Everything except performance | `pytest -m "not performance"` |
| One file / one test | `pytest tests/test_orders.py::test_cancel_twice_is_409` |
| Parallel | `pytest -n 4` |
| Retry flaky tests | `pytest --reruns 2` |
| Another environment | `pytest --env staging` |
| Any URL | `$env:API_BASE_URL="https://qa.myapp.com/api"; pytest` |

## Project layout

```
api-automation-framework/
├── config/environments.json   # per-environment settings (URL, timeouts, SLA, credentials)
├── framework/                 # reusable core – no test logic here
│   ├── api_client.py          # HTTP client: base URL, auth, retries, timing, logging
│   ├── assertions.py          # expect(response).status(..).json_schema(..).field(..)
│   ├── schema_validator.py    # JSON Schema validation with $ref support
│   ├── data_factory.py        # build_user / build_product / build_order / load_test_data
│   ├── config.py              # loads config + environment-variable overrides
│   └── services/              # one class per API resource (Auth, Users, Products, Orders)
├── schemas/                   # response contracts (*.json)
├── data/                      # data-driven test inputs (*.json)
├── mock_server/demo_api.py    # bundled demo Shop API (standard library only)
├── tests/                     # the test suite + conftest.py fixtures
├── docs/                      # full documentation
├── run_tests.ps1              # one-command runner
└── .github/workflows/         # CI pipeline
```

## Documentation

- [Framework guide](docs/FRAMEWORK_GUIDE.md): architecture, configuration, writing tests, reporting, CI, troubleshooting
- [Test catalog](docs/TEST_CATALOG.md): every scenario the suite covers, by endpoint
- [Demo API reference](docs/DEMO_API.md): endpoints, rules and error codes of the system under test
