"""Order processing service enforcing atomic transactions and stock integrity."""

from decimal import Decimal
import uuid

from app.extensions import db
from app.models import utc_now
from app.models.customer import Customer
from app.models.inventory import Inventory
from app.models.order import Order
from app.models.order_item import OrderItem
from app.models.product import Product
from app.models.stock_movement import StockMovement
from app.services.inventory_service import apply_stock_change
from app.utils.validators import AppValidationError, parse_positive_int

ALLOWED_STATUS_TRANSITIONS = {
    Order.STATUS_PENDING: {Order.STATUS_PROCESSING, Order.STATUS_COMPLETED},
    Order.STATUS_PROCESSING: {Order.STATUS_COMPLETED},
    Order.STATUS_COMPLETED: set(),
    Order.STATUS_CANCELLED: set(),
}


def _generate_order_number() -> str:
    """Generate a unique human-readable order number."""
    date_part = utc_now().strftime("%Y%m%d")
    suffix = uuid.uuid4().hex[:8].upper()
    return f"ORD-{date_part}-{suffix}"


def create_order(data: dict, user_id: int) -> Order:
    """
    Create a multi-product customer order in one atomic database transaction:
    1. Validate customer & order line items.
    2. Lock inventory rows in sorted product_id order.
    3. Verify stock availability for all items before creating records.
    4. Snapshot product selling_price into order_items.unit_price.
    5. Deduct inventory and record SALE stock movements.
    6. Roll back everything if any step fails.
    """
    customer_id = parse_positive_int(data.get("customer_id"), "customer_id")
    raw_items = data.get("items")
    if not isinstance(raw_items, list) or len(raw_items) == 0:
        raise AppValidationError("Order must include at least one item", 400)

    # Consolidate quantities by product_id to prevent duplicate line items & duplicate deductions
    consolidated: dict[int, int] = {}
    for idx, item in enumerate(raw_items):
        if not isinstance(item, dict):
            raise AppValidationError(f"Item at index {idx} must be an object", 400)
        pid = parse_positive_int(item.get("product_id"), f"items[{idx}].product_id")
        qty = parse_positive_int(item.get("quantity"), f"items[{idx}].quantity")
        consolidated[pid] = consolidated.get(pid, 0) + qty

    try:
        customer = db.session.get(Customer, customer_id)
        if not customer:
            raise AppValidationError(f"Customer {customer_id} not found", 404)
        if not customer.is_active:
            raise AppValidationError("Cannot create order for an inactive customer", 409)

        sorted_pids = sorted(consolidated.keys())
        inventories = (
            db.session.query(Inventory)
            .filter(Inventory.product_id.in_(sorted_pids))
            .order_by(Inventory.product_id.asc())
            .with_for_update()
            .all()
        )
        inv_map = {inv.product_id: inv for inv in inventories}

        products = (
            db.session.query(Product)
            .filter(Product.product_id.in_(sorted_pids))
            .order_by(Product.product_id.asc())
            .all()
        )
        prod_map = {p.product_id: p for p in products}

        # Validate all products and stock availability before any mutation
        insufficient_errors = []
        for pid in sorted_pids:
            product = prod_map.get(pid)
            if not product:
                raise AppValidationError(f"Product {pid} not found", 404)
            if not product.is_active:
                raise AppValidationError(
                    f"Product '{product.product_name}' is inactive and cannot be ordered",
                    409,
                )
            inv = inv_map.get(pid)
            available = inv.available_quantity if inv else 0
            requested = consolidated[pid]
            if available < requested:
                insufficient_errors.append(
                    {
                        "product_id": pid,
                        "sku": product.sku,
                        "product_name": product.product_name,
                        "available_quantity": available,
                        "requested_quantity": requested,
                    }
                )

        if insufficient_errors:
            raise AppValidationError(
                "Insufficient stock for one or more products",
                status_code=409,
                errors=insufficient_errors,
            )

        order = Order(
            customer_id=customer_id,
            order_number=_generate_order_number(),
            order_date=utc_now(),
            total_amount=Decimal("0.00"),
            order_status=Order.STATUS_PENDING,
            created_by=user_id,
        )
        db.session.add(order)
        db.session.flush()

        total_amount = Decimal("0.00")
        for pid in sorted_pids:
            product = prod_map[pid]
            qty = consolidated[pid]
            unit_price = Decimal(product.selling_price).quantize(Decimal("0.01"))
            subtotal = (unit_price * qty).quantize(Decimal("0.01"))
            total_amount += subtotal

            order_item = OrderItem(
                order_id=order.order_id,
                product_id=pid,
                quantity=qty,
                unit_price=unit_price,
                subtotal=subtotal,
            )
            db.session.add(order_item)

            apply_stock_change(
                product_id=pid,
                movement_type=StockMovement.TYPE_SALE,
                delta=-qty,
                reason=f"Sale for order {order.order_number}",
                user_id=user_id,
                reference_order_id=order.order_id,
                require_active_product=True,
                commit=False,
            )

        order.total_amount = total_amount.quantize(Decimal("0.01"))
        db.session.commit()
        return order
    except Exception:
        db.session.rollback()
        raise


def update_order_status(order_id: int, new_status: str, user_id: int) -> Order:
    """Update order status along allowed lifecycle transitions."""
    if new_status not in Order.VALID_STATUSES:
        raise AppValidationError(
            f"Invalid order_status '{new_status}'. Must be one of {', '.join(Order.VALID_STATUSES)}",
            400,
        )

    if new_status == Order.STATUS_CANCELLED:
        return cancel_order(order_id, user_id, reason="Order cancelled via status update")

    try:
        order = (
            db.session.query(Order)
            .filter(Order.order_id == order_id)
            .with_for_update()
            .first()
        )
        if not order:
            raise AppValidationError(f"Order {order_id} not found", 404)

        if order.order_status == new_status:
            return order

        allowed = ALLOWED_STATUS_TRANSITIONS.get(order.order_status, set())
        if new_status not in allowed:
            raise AppValidationError(
                f"Cannot transition order from '{order.order_status}' to '{new_status}'",
                409,
            )

        order.order_status = new_status
        db.session.commit()
        return order
    except Exception:
        db.session.rollback()
        raise


def cancel_order(order_id: int, user_id: int, reason: str | None = None) -> Order:
    """
    Cancel an eligible order (Pending or Processing) and restore stock atomically.
    Prevents repeated cancellation and repeated stock restoration.
    """
    try:
        order = (
            db.session.query(Order)
            .filter(Order.order_id == order_id)
            .with_for_update()
            .first()
        )
        if not order:
            raise AppValidationError(f"Order {order_id} not found", 404)

        if order.order_status == Order.STATUS_CANCELLED:
            raise AppValidationError("Order is already cancelled", 409)

        if order.order_status not in Order.CANCELLABLE_STATUSES:
            raise AppValidationError(
                f"Orders with status '{order.order_status}' cannot be cancelled",
                409,
            )

        existing_return = StockMovement.query.filter_by(
            reference_order_id=order.order_id,
            movement_type=StockMovement.TYPE_SALE_RETURN,
        ).first()
        if existing_return:
            raise AppValidationError(
                "Stock restoration has already been recorded for this order", 409
            )

        cancel_reason = (
            reason.strip()
            if isinstance(reason, str) and reason.strip()
            else f"Order {order.order_number} cancelled"
        )[:255]

        items = sorted(order.items, key=lambda item: item.product_id)
        for item in items:
            apply_stock_change(
                product_id=item.product_id,
                movement_type=StockMovement.TYPE_SALE_RETURN,
                delta=item.quantity,
                reason=cancel_reason,
                user_id=user_id,
                reference_order_id=order.order_id,
                require_active_product=False,
                commit=False,
            )

        order.order_status = Order.STATUS_CANCELLED
        db.session.commit()
        return order
    except Exception:
        db.session.rollback()
        raise
