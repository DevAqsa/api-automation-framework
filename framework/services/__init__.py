"""Service objects: one class per API resource. Tests call these instead of raw URLs,
so an endpoint change is fixed in one place."""

from framework.services.auth_api import AuthAPI
from framework.services.base import BaseService
from framework.services.orders_api import OrdersAPI
from framework.services.products_api import ProductsAPI
from framework.services.users_api import UsersAPI

__all__ = ["AuthAPI", "BaseService", "OrdersAPI", "ProductsAPI", "UsersAPI"]
