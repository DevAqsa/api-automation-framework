"""Demo "Shop API" used as the system under test when running locally.

It needs only the Python standard library, so the suite runs offline and in CI with no
external dependency. Point ``API_BASE_URL`` at a real deployment to test that instead.

Run it on its own:   python -m mock_server.demo_api --port 8000

Endpoints
---------
GET    /health
POST   /auth/login                  {username, password}         -> token
GET    /auth/me                     (auth)
GET    /users?page&limit            (auth)
POST   /users                       (auth)  {name, email, role?}
GET    /users/{id}                  (auth)
PUT    /users/{id}                  (auth)  full replace
PATCH  /users/{id}                  (auth)  partial update
DELETE /users/{id}                  (auth)
GET    /products?category&page&limit       public
GET    /products/{id}                       public
POST   /products                    (auth)  {name, price, category, stock}
PUT    /products/{id}               (auth)
PATCH  /products/{id}               (auth)
DELETE /products/{id}               (auth)
GET    /orders?user_id&page&limit   (auth)
POST   /orders                      (auth)  {user_id, items:[{product_id, quantity}]}
GET    /orders/{id}                 (auth)
POST   /orders/{id}/cancel          (auth)
"""

from __future__ import annotations

import argparse
import json
import re
import secrets
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlparse

VERSION = "1.0.0"
USERS_CREDENTIALS = {"admin": "admin123"}
ROLES = {"admin", "customer"}
CATEGORIES = {"books", "electronics", "home", "toys"}
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
TOKEN_TTL = 3600


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, details: list[str] | None = None) -> None:
        super().__init__(message)
        self.status, self.code, self.message, self.details = status, code, message, details


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Store:
    """In-memory data, guarded by one lock so parallel requests stay consistent."""

    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.started = time.time()
        self.tokens: dict[str, float] = {}
        self.users: dict[int, dict[str, Any]] = {}
        self.products: dict[int, dict[str, Any]] = {}
        self.orders: dict[int, dict[str, Any]] = {}
        self._ids = {"users": 0, "products": 0, "orders": 0}
        self._seed()

    def next_id(self, kind: str) -> int:
        self._ids[kind] += 1
        return self._ids[kind]

    def _seed(self) -> None:
        for name, email, role in [
            ("Admin User", "admin@shop.test", "admin"),
            ("Ana Silva", "ana@shop.test", "customer"),
            ("Bilal Khan", "bilal@shop.test", "customer"),
        ]:
            uid = self.next_id("users")
            self.users[uid] = {"id": uid, "name": name, "email": email, "role": role, "created_at": _now()}
        for name, price, category, stock in [
            ("Clean Code", 32.5, "books", 50),
            ("USB-C Cable", 9.99, "electronics", 200),
            ("Desk Lamp", 24.0, "home", 30),
            ("Puzzle 1000", 15.75, "toys", 5),
        ]:
            pid = self.next_id("products")
            self.products[pid] = {
                "id": pid, "name": name, "price": price, "category": category, "stock": stock, "created_at": _now(),
            }


# ---------------------------------------------------------------- validation
def _require_object(body: Any) -> dict[str, Any]:
    if not isinstance(body, dict):
        raise ApiError(400, "VALIDATION_ERROR", "Request body must be a JSON object")
    return body


def _validate_user(body: dict[str, Any], partial: bool) -> dict[str, Any]:
    errors: list[str] = []
    allowed = {"name", "email", "role"}
    unknown = set(body) - allowed
    if unknown:
        errors.append(f"unknown fields: {', '.join(sorted(unknown))}")
    if not partial:
        for field in ("name", "email"):
            if field not in body:
                errors.append(f"{field} is required")
    if "name" in body and (not isinstance(body["name"], str) or not body["name"].strip()):
        errors.append("name must be a non-empty string")
    if "name" in body and isinstance(body["name"], str) and len(body["name"]) > 100:
        errors.append("name must be at most 100 characters")
    if "email" in body and (not isinstance(body["email"], str) or not EMAIL_RE.match(body["email"])):
        errors.append("email must be a valid email address")
    if "role" in body and body["role"] not in ROLES:
        errors.append(f"role must be one of {sorted(ROLES)}")
    if partial and not body:
        errors.append("at least one field is required")
    if errors:
        raise ApiError(400, "VALIDATION_ERROR", "Invalid user data", errors)
    return {k: body[k] for k in allowed if k in body}


def _validate_product(body: dict[str, Any], partial: bool) -> dict[str, Any]:
    errors: list[str] = []
    allowed = {"name", "price", "category", "stock"}
    unknown = set(body) - allowed
    if unknown:
        errors.append(f"unknown fields: {', '.join(sorted(unknown))}")
    if not partial:
        for field in sorted(allowed):
            if field not in body:
                errors.append(f"{field} is required")
    if "name" in body and (not isinstance(body["name"], str) or not body["name"].strip()):
        errors.append("name must be a non-empty string")
    price = body.get("price")
    if "price" in body and (isinstance(price, bool) or not isinstance(price, (int, float)) or price <= 0):
        errors.append("price must be a number greater than 0")
    if "category" in body and body["category"] not in CATEGORIES:
        errors.append(f"category must be one of {sorted(CATEGORIES)}")
    stock = body.get("stock")
    if "stock" in body and (isinstance(stock, bool) or not isinstance(stock, int) or stock < 0):
        errors.append("stock must be an integer >= 0")
    if partial and not body:
        errors.append("at least one field is required")
    if errors:
        raise ApiError(400, "VALIDATION_ERROR", "Invalid product data", errors)
    return {k: body[k] for k in allowed if k in body}


def _paging(query: dict[str, str]) -> tuple[int, int]:
    try:
        page = int(query.get("page", 1))
        limit = int(query.get("limit", 10))
    except ValueError:
        raise ApiError(400, "VALIDATION_ERROR", "page and limit must be integers") from None
    if page < 1 or not 1 <= limit <= 100:
        raise ApiError(400, "VALIDATION_ERROR", "page must be >= 1 and limit between 1 and 100")
    return page, limit


def _paged(items: list[dict[str, Any]], query: dict[str, str]) -> dict[str, Any]:
    page, limit = _paging(query)
    start = (page - 1) * limit
    return {"data": items[start:start + limit], "page": page, "limit": limit, "total": len(items)}


# ---------------------------------------------------------------- handler
class Handler(BaseHTTPRequestHandler):
    store: Store  # set by make_server
    protocol_version = "HTTP/1.1"
    server_version = "ShopDemoAPI/" + VERSION

    def log_message(self, *args: Any) -> None:  # keep test output clean
        pass

    # entry points
    def do_GET(self) -> None:
        self._dispatch("GET")

    def do_POST(self) -> None:
        self._dispatch("POST")

    def do_PUT(self) -> None:
        self._dispatch("PUT")

    def do_PATCH(self) -> None:
        self._dispatch("PATCH")

    def do_DELETE(self) -> None:
        self._dispatch("DELETE")

    # plumbing
    def _send(self, status: int, body: Any = None) -> None:
        payload = b"" if body is None else json.dumps(body).encode()
        self.send_response(status)
        if body is not None:
            self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("X-Request-Id", secrets.token_hex(8))
        self.end_headers()
        self.wfile.write(payload)

    def _body(self) -> Any:
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""
        if not raw:
            return None
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            raise ApiError(400, "INVALID_JSON", "Request body is not valid JSON") from None

    def _auth(self) -> None:
        header = self.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            raise ApiError(401, "UNAUTHORIZED", "Missing bearer token")
        token = header[7:]
        with self.store.lock:
            expires = self.store.tokens.get(token)
        if expires is None or expires < time.time():
            raise ApiError(401, "UNAUTHORIZED", "Invalid or expired token")

    def _dispatch(self, method: str) -> None:
        url = urlparse(self.path)
        query = {k: v[-1] for k, v in parse_qs(url.query).items()}
        parts = [p for p in url.path.split("/") if p]
        try:
            body = self._body() if method in {"POST", "PUT", "PATCH"} else None
            status, result = self._route(method, parts, query, body)
            self._send(status, result)
        except ApiError as err:
            error: dict[str, Any] = {"code": err.code, "message": err.message}
            if err.details:
                error["details"] = err.details
            self._send(err.status, {"error": error})
        except Exception as exc:  # pragma: no cover - surfaced as 500 for visibility
            self._send(500, {"error": {"code": "INTERNAL_ERROR", "message": str(exc)}})

    @staticmethod
    def _int_id(raw: str, kind: str) -> int:
        if not raw.isdigit():
            raise ApiError(400, "VALIDATION_ERROR", f"{kind} id must be a positive integer")
        return int(raw)

    def _route(self, method: str, parts: list[str], query: dict[str, str], body: Any) -> tuple[int, Any]:
        s = self.store
        match parts:
            case ["health"] if method == "GET":
                return 200, {"status": "ok", "version": VERSION, "uptime_seconds": round(time.time() - s.started, 3)}

            # ---------------- auth
            case ["auth", "login"] if method == "POST":
                body = _require_object(body)
                missing = [f for f in ("username", "password") if not body.get(f)]
                if missing:
                    raise ApiError(400, "VALIDATION_ERROR", "Missing credentials", [f"{f} is required" for f in missing])
                if USERS_CREDENTIALS.get(body["username"]) != body["password"]:
                    raise ApiError(401, "INVALID_CREDENTIALS", "Username or password is incorrect")
                token = secrets.token_urlsafe(32)
                with s.lock:
                    s.tokens[token] = time.time() + TOKEN_TTL
                return 200, {"access_token": token, "token_type": "Bearer", "expires_in": TOKEN_TTL}
            case ["auth", "me"] if method == "GET":
                self._auth()
                return 200, s.users[1]

            # ---------------- users
            case ["users"]:
                self._auth()
                if method == "GET":
                    with s.lock:
                        return 200, _paged(list(s.users.values()), query)
                if method == "POST":
                    data = _validate_user(_require_object(body), partial=False)
                    with s.lock:
                        if any(u["email"].lower() == data["email"].lower() for u in s.users.values()):
                            raise ApiError(409, "CONFLICT", "A user with this email already exists")
                        uid = s.next_id("users")
                        user = {"id": uid, "role": "customer", **data, "created_at": _now()}
                        user = {k: user[k] for k in ("id", "name", "email", "role", "created_at")}
                        s.users[uid] = user
                    return 201, user
            case ["users", raw_id]:
                self._auth()
                uid = self._int_id(raw_id, "user")
                with s.lock:
                    user = s.users.get(uid)
                    if user is None:
                        raise ApiError(404, "NOT_FOUND", f"User {uid} not found")
                    if method == "GET":
                        return 200, user
                    if method in {"PUT", "PATCH"}:
                        data = _validate_user(_require_object(body), partial=method == "PATCH")
                        if "email" in data and any(
                            u["email"].lower() == data["email"].lower() and u["id"] != uid for u in s.users.values()
                        ):
                            raise ApiError(409, "CONFLICT", "A user with this email already exists")
                        if method == "PUT":
                            data.setdefault("role", "customer")
                        user.update(data)
                        return 200, user
                    if method == "DELETE":
                        del s.users[uid]
                        return 204, None

            # ---------------- products
            case ["products"]:
                if method == "GET":
                    category = query.get("category")
                    if category and category not in CATEGORIES:
                        raise ApiError(400, "VALIDATION_ERROR", f"category must be one of {sorted(CATEGORIES)}")
                    with s.lock:
                        items = [p for p in s.products.values() if not category or p["category"] == category]
                    return 200, _paged(items, query)
                if method == "POST":
                    self._auth()
                    data = _validate_product(_require_object(body), partial=False)
                    with s.lock:
                        pid = s.next_id("products")
                        product = {"id": pid, **data, "created_at": _now()}
                        s.products[pid] = product
                    return 201, product
            case ["products", raw_id]:
                pid = self._int_id(raw_id, "product")
                if method != "GET":
                    self._auth()
                with s.lock:
                    product = s.products.get(pid)
                    if product is None:
                        raise ApiError(404, "NOT_FOUND", f"Product {pid} not found")
                    if method == "GET":
                        return 200, product
                    if method in {"PUT", "PATCH"}:
                        product.update(_validate_product(_require_object(body), partial=method == "PATCH"))
                        return 200, product
                    if method == "DELETE":
                        del s.products[pid]
                        return 204, None

            # ---------------- orders
            case ["orders"]:
                self._auth()
                if method == "GET":
                    with s.lock:
                        orders = list(s.orders.values())
                    if "user_id" in query:
                        uid = self._int_id(query["user_id"], "user")
                        orders = [o for o in orders if o["user_id"] == uid]
                    return 200, _paged(orders, query)
                if method == "POST":
                    return 201, self._create_order(_require_object(body))
            case ["orders", raw_id]:
                self._auth()
                oid = self._int_id(raw_id, "order")
                if method == "GET":
                    with s.lock:
                        order = s.orders.get(oid)
                    if order is None:
                        raise ApiError(404, "NOT_FOUND", f"Order {oid} not found")
                    return 200, order
            case ["orders", raw_id, "cancel"] if method == "POST":
                self._auth()
                oid = self._int_id(raw_id, "order")
                with s.lock:
                    order = s.orders.get(oid)
                    if order is None:
                        raise ApiError(404, "NOT_FOUND", f"Order {oid} not found")
                    if order["status"] == "cancelled":
                        raise ApiError(409, "CONFLICT", "Order is already cancelled")
                    for line in order["items"]:
                        if line["product_id"] in s.products:
                            s.products[line["product_id"]]["stock"] += line["quantity"]
                    order["status"] = "cancelled"
                    return 200, order

        known_prefix = parts[:1] in (["health"], ["auth"], ["users"], ["products"], ["orders"])
        if known_prefix and len(parts) <= 3:
            raise ApiError(405, "METHOD_NOT_ALLOWED", f"{method} is not allowed on /{'/'.join(parts)}")
        raise ApiError(404, "NOT_FOUND", f"No route for {method} /{'/'.join(parts)}")

    def _create_order(self, body: dict[str, Any]) -> dict[str, Any]:
        s = self.store
        errors: list[str] = []
        user_id, items = body.get("user_id"), body.get("items")
        if isinstance(user_id, bool) or not isinstance(user_id, int):
            errors.append("user_id must be an integer")
        if not isinstance(items, list) or not items:
            errors.append("items must be a non-empty list")
        else:
            for i, line in enumerate(items):
                if not isinstance(line, dict):
                    errors.append(f"items[{i}] must be an object")
                    continue
                if not isinstance(line.get("product_id"), int):
                    errors.append(f"items[{i}].product_id must be an integer")
                qty = line.get("quantity")
                if isinstance(qty, bool) or not isinstance(qty, int) or qty < 1:
                    errors.append(f"items[{i}].quantity must be an integer >= 1")
        if errors:
            raise ApiError(400, "VALIDATION_ERROR", "Invalid order data", errors)

        with s.lock:
            if user_id not in s.users:
                raise ApiError(404, "NOT_FOUND", f"User {user_id} not found")
            # Merge repeated products so the stock check covers the combined quantity.
            wanted: dict[int, int] = {}
            for line in items:
                wanted[line["product_id"]] = wanted.get(line["product_id"], 0) + line["quantity"]
            for pid, qty in wanted.items():
                if pid not in s.products:
                    raise ApiError(404, "NOT_FOUND", f"Product {pid} not found")
                if s.products[pid]["stock"] < qty:
                    raise ApiError(
                        409, "INSUFFICIENT_STOCK",
                        f"Only {s.products[pid]['stock']} of product {pid} left, requested {qty}",
                    )
            lines = []
            for pid, qty in wanted.items():
                product = s.products[pid]
                product["stock"] -= qty
                lines.append({
                    "product_id": pid, "quantity": qty,
                    "unit_price": product["price"], "line_total": round(product["price"] * qty, 2),
                })
            oid = s.next_id("orders")
            order = {
                "id": oid, "user_id": user_id, "items": lines,
                "total": round(sum(line["line_total"] for line in lines), 2),
                "status": "created", "created_at": _now(),
            }
            s.orders[oid] = order
            return order


def make_server(host: str = "127.0.0.1", port: int = 0) -> ThreadingHTTPServer:
    """Create a server with fresh data. Port 0 picks a free port (see ``server.server_port``)."""
    handler = type("BoundHandler", (Handler,), {"store": Store()})
    server = ThreadingHTTPServer((host, port), handler)
    server.daemon_threads = True
    return server


def start_in_background(host: str = "127.0.0.1", port: int = 0) -> ThreadingHTTPServer:
    server = make_server(host, port)
    threading.Thread(target=server.serve_forever, name="demo-api", daemon=True).start()
    return server


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the demo Shop API")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    srv = make_server(args.host, args.port)
    print(f"Demo API running on http://{args.host}:{srv.server_port}  (Ctrl+C to stop)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        srv.server_close()
