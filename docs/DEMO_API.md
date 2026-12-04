# Demo Shop API Reference

The bundled system under test (`mock_server/demo_api.py`). It keeps data in memory,
starts with seed data, and resets each time it starts.

Seed data: users 1–3 (user 1 is the admin), products 1–4 (one per category).
Login: `admin` / `admin123`.

## Conventions

- JSON in, JSON out. Every response has an `X-Request-Id` header.
- Protected endpoints need `Authorization: Bearer <token>` (token lifetime: 3600 s).
- Lists are paged: `?page=1&limit=10` (limit 1–100) → `{"data": [...], "page", "limit", "total"}`.
- Errors always use one shape:

```json
{"error": {"code": "VALIDATION_ERROR", "message": "Invalid user data", "details": ["email is required"]}}
```

## Endpoints

| Method | Path | Auth | Success | Notes |
|---|---|---|---|---|
| GET | `/health` | – | 200 | `{status, version, uptime_seconds}` |
| POST | `/auth/login` | – | 200 | `{username, password}` → `{access_token, token_type, expires_in}` |
| GET | `/auth/me` | ✔ | 200 | The admin user |
| GET | `/users` | ✔ | 200 | Paged |
| POST | `/users` | ✔ | 201 | `{name, email, role?}`, role defaults to `customer` |
| GET | `/users/{id}` | ✔ | 200 | |
| PUT | `/users/{id}` | ✔ | 200 | Full replace; name + email required |
| PATCH | `/users/{id}` | ✔ | 200 | Partial; at least one field |
| DELETE | `/users/{id}` | ✔ | 204 | |
| GET | `/products` | – | 200 | Paged; `?category=` filter |
| GET | `/products/{id}` | – | 200 | |
| POST | `/products` | ✔ | 201 | `{name, price, category, stock}` |
| PUT / PATCH | `/products/{id}` | ✔ | 200 | |
| DELETE | `/products/{id}` | ✔ | 204 | |
| GET | `/orders` | ✔ | 200 | Paged; `?user_id=` filter |
| POST | `/orders` | ✔ | 201 | `{user_id, items: [{product_id, quantity}]}` |
| GET | `/orders/{id}` | ✔ | 200 | |
| POST | `/orders/{id}/cancel` | ✔ | 200 | Sets `status: cancelled`, returns stock |

## Business rules

**Users**: name is a non-empty string of at most 100 characters; email must be valid and
unique (case-insensitive); role is `admin` or `customer`; unknown fields are rejected.

**Products**: price is a number > 0; stock is an integer ≥ 0; category is one of `books`,
`electronics`, `home`, `toys`; all four fields required on create/PUT.

**Orders**:
- The user and every product must exist (otherwise 404).
- Lines for the same product are merged into one line.
- If any line exceeds stock, the whole order is rejected with 409 and **no** stock changes.
- On success stock is reduced; `line_total = unit_price × quantity`, `total = Σ line_total`.
- Cancelling returns stock; cancelling twice is 409.

## Status and error codes

| HTTP | `error.code` | When |
|---|---|---|
| 400 | `VALIDATION_ERROR` | Missing/invalid fields, bad paging, non-numeric id, body not an object |
| 400 | `INVALID_JSON` | Body is not parseable JSON |
| 401 | `UNAUTHORIZED` | Missing, invalid or expired token |
| 401 | `INVALID_CREDENTIALS` | Wrong username or password |
| 404 | `NOT_FOUND` | Unknown id or route |
| 405 | `METHOD_NOT_ALLOWED` | Known path, unsupported method |
| 409 | `CONFLICT` | Duplicate email, order already cancelled |
| 409 | `INSUFFICIENT_STOCK` | Order quantity above available stock |
| 500 | `INTERNAL_ERROR` | Unexpected server error |
