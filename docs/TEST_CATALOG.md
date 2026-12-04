# Test Catalog

**112 tests** in 8 modules. Last full run: 112 passed (serial ≈1 s, 4 workers ≈2.5 s).

| Module | Tests | Area |
|---|---:|---|
| `test_users.py` | 35 | `/users` CRUD, paging, validation, conflicts |
| `test_products.py` | 24 | `/products` public read, admin write, validation |
| `test_orders.py` | 21 | `/orders` totals, stock, validation, cancel |
| `test_auth.py` | 14 | Login, tokens, protected-endpoint access |
| `test_framework_unit.py` | 6 | Framework helpers (no HTTP) |
| `test_performance.py` | 5 | Response-time SLA, p95 under concurrency |
| `test_health.py` | 4 | Health, request id, unknown route, wrong method |
| `test_e2e_flows.py` | 3 | Multi-step business flows |

| Marker | Tests |
|---|---:|
| `negative` | 62 |
| `regression` | 22 |
| `smoke` | 12 |
| `contract` | 8 |
| `performance` | 5 |
| `e2e` | 3 |

Parametrized tests count once per case. Some tests carry no type marker (only an area
marker), so the type counts do not add up to 112.

## Health — `test_health.py`

| Test | Type | Checks |
|---|---|---|
| `test_health_returns_ok` | smoke, contract | 200, JSON, schema, within SLA |
| `test_responses_carry_request_id` | smoke | `X-Request-Id` header present |
| `test_unknown_route_returns_404` | negative | 404 `NOT_FOUND`, error schema |
| `test_wrong_method_returns_405` | negative | 405 `METHOD_NOT_ALLOWED` |

## Auth — `test_auth.py`

| Test | Type | Checks |
|---|---|---|
| `test_login_with_valid_credentials_returns_token` | smoke, contract | 200, login schema, Bearer type |
| `test_each_login_issues_a_new_token` | – | Tokens are unique per login |
| `test_token_grants_access_to_me` | – | Token works on `/auth/me` |
| `test_login_with_invalid_credentials_is_rejected` ×3 | negative | Wrong password, unknown user, case-sensitive username → 401, no token leaked |
| `test_login_with_missing_fields_is_400` ×3 | negative | Missing username / password / both |
| `test_login_with_malformed_json_is_400` | negative | `INVALID_JSON` |
| `test_protected_endpoint_rejects_bad_auth` ×4 | negative | No header, invalid token, Basic scheme, empty token → 401 |

## Users — `test_users.py`

| Test | Type | Checks |
|---|---|---|
| `test_list_users` | smoke, contract | List schema, default paging |
| `test_list_users_pagination` | regression | Pages have the right size and do not overlap |
| `test_page_beyond_total_is_empty` | regression | Empty `data` past the end |
| `test_invalid_pagination_is_400` ×4 | negative | page 0, limit 0, limit 101, non-numeric page |
| `test_get_user_by_id` | smoke, contract | Schema, matches created record |
| `test_get_missing_user_is_404` | negative | 404 |
| `test_get_user_with_non_numeric_id_is_400` | negative | 400 |
| `test_create_user` | smoke | 201, schema, echoes payload |
| `test_create_user_defaults_role_to_customer` | regression | Default role |
| `test_created_user_is_readable` | regression | Persistence |
| `test_create_user_validation` ×7 | negative | Data-driven from `data/invalid_users.json` |
| `test_create_user_name_over_100_chars_is_400` | negative | Boundary: 101 chars |
| `test_create_user_name_exactly_100_chars_is_accepted` | regression | Boundary: 100 chars |
| `test_create_user_with_non_object_body_is_400` ×3 | negative | Array / string / number body |
| `test_duplicate_email_is_409` | negative | Case-insensitive uniqueness |
| `test_put_replaces_user` | regression | Full replace |
| `test_put_without_role_resets_to_customer` | regression | PUT semantics |
| `test_put_requires_all_fields` | negative | 400 |
| `test_patch_updates_only_given_fields` | regression | Partial update, persisted |
| `test_patch_with_empty_body_is_400` | negative | 400 |
| `test_patch_to_existing_email_is_409` | negative | Conflict on update |
| `test_update_missing_user_is_404` | negative | 404 |
| `test_delete_user` | smoke | 204, empty body, then 404 |
| `test_delete_twice_is_404` | negative | Idempotency of failure |

## Products — `test_products.py`

| Test | Type | Checks |
|---|---|---|
| `test_list_products_is_public` | smoke, contract | No token needed |
| `test_filter_products_by_category` ×4 | regression | Each category filter |
| `test_filter_by_unknown_category_is_400` | negative | 400 |
| `test_get_product_is_public` | smoke, contract | Schema, matches created record |
| `test_get_missing_product_is_404` | negative | 404 |
| `test_create_product` | smoke | 201, schema |
| `test_create_product_with_zero_stock_is_allowed` | regression | Boundary: stock 0 |
| `test_create_product_requires_auth` | negative | 401 |
| `test_create_product_validation` ×7 | negative | Data-driven from `data/invalid_products.json` |
| `test_create_product_missing_all_fields_lists_each` | negative | Every missing field reported |
| `test_put_replaces_product` | regression | Full replace |
| `test_patch_price` | regression | Partial update |
| `test_patch_product_requires_auth` | negative | 401 |
| `test_delete_product` | smoke | 204, then 404 |
| `test_delete_product_requires_auth` | negative | 401 |

## Orders — `test_orders.py`

| Test | Type | Checks |
|---|---|---|
| `test_create_order` | smoke, contract | 201, schema, status `created` |
| `test_order_total_is_calculated` | regression | Line totals and order total |
| `test_order_reduces_stock` | regression | Stock decremented |
| `test_repeated_product_lines_are_merged` | regression | Duplicate lines merged |
| `test_order_for_entire_stock_is_allowed` | regression | Boundary: stock reaches 0 |
| `test_order_over_stock_is_409_and_stock_unchanged` | negative | 409, no side effect |
| `test_failed_multi_line_order_changes_no_stock` | negative | All-or-nothing |
| `test_create_order_validation` ×6 | negative | Missing/invalid user_id, items, quantity, product_id |
| `test_order_for_unknown_user_is_404` | negative | 404 |
| `test_order_for_unknown_product_is_404` | negative | 404 |
| `test_orders_require_auth` | negative | 401 |
| `test_get_order` | regression, contract | Schema, matches created order |
| `test_list_orders_filtered_by_user` | regression | `user_id` filter |
| `test_get_missing_order_is_404` | negative | 404 |
| `test_cancel_order_restores_stock` | regression | Status + stock returned |
| `test_cancel_twice_is_409` | negative | 409 |

## End-to-end — `test_e2e_flows.py`

| Test | Flow |
|---|---|
| `test_customer_purchase_lifecycle` | Sign up → product listed → order → history → cancel → stock restored |
| `test_stock_runs_out_across_customers` | Two customers compete for limited stock |
| `test_admin_manages_catalog` | Create → visible publicly and in category → reprice → delete → 404 |

## Performance — `test_performance.py`

| Test | Checks |
|---|---|
| `test_public_endpoint_within_sla` ×3 | `/health`, `/products`, `/products/1` within `sla_ms` |
| `test_authenticated_list_within_sla` | `/users` within `sla_ms` |
| `test_p95_latency_under_concurrent_load` | 20 requests over 10 threads all succeed; p95 ≤ `sla_ms` |

## Framework unit tests — `test_framework_unit.py`

Path resolution, missing-path handling, secret masking, readable schema errors,
env-var overrides, unknown-environment error.
