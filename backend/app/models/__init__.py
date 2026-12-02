"""SQLAlchemy models package exporting all domain entities."""

from datetime import datetime, timezone


def utc_now() -> datetime:
    """Return current UTC timestamp without tzinfo for MySQL DATETIME consistency."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


from app.models.category import Category  # noqa: E402
from app.models.customer import Customer  # noqa: E402
from app.models.inventory import Inventory  # noqa: E402
from app.models.order import Order  # noqa: E402
from app.models.order_item import OrderItem  # noqa: E402
from app.models.product import Product  # noqa: E402
from app.models.stock_movement import StockMovement  # noqa: E402
from app.models.user import User  # noqa: E402

__all__ = [
    "utc_now",
    "User",
    "Category",
    "Product",
    "Customer",
    "Inventory",
    "Order",
    "OrderItem",
    "StockMovement",
]
