"""Inventory service ensuring non-negative stock and complete movement audit logs."""

from app.extensions import db
from app.models.inventory import Inventory
from app.models.product import Product
from app.models.stock_movement import StockMovement
from app.utils.validators import (
    AppValidationError,
    parse_non_negative_int,
    parse_positive_int,
    require_non_empty_str,
)


def apply_stock_change(
    product_id: int,
    movement_type: str,
    delta: int,
    reason: str,
    user_id: int,
    reference_order_id: int | None = None,
    require_active_product: bool = True,
    commit: bool = True,
) -> tuple[Inventory, StockMovement]:
    """Atomically mutate inventory with row locking and append a StockMovement."""
    if movement_type not in StockMovement.VALID_TYPES:
        raise AppValidationError(f"Invalid movement type: {movement_type}", 400)

    product = db.session.get(Product, product_id)
    if not product:
        raise AppValidationError(f"Product {product_id} not found", 404)
    if require_active_product and not product.is_active:
        raise AppValidationError(
            f"Product '{product.product_name}' is inactive and cannot accept stock changes",
            409,
        )

    inventory = (
        db.session.query(Inventory)
        .filter(Inventory.product_id == product_id)
        .with_for_update()
        .first()
    )
    if not inventory:
        inventory = Inventory(product_id=product_id, available_quantity=0)
        db.session.add(inventory)
        db.session.flush()

    previous_stock = inventory.available_quantity
    new_stock = previous_stock + delta
    if new_stock < 0:
        raise AppValidationError(
            f"Insufficient stock for '{product.product_name}' (SKU: {product.sku}). "
            f"Available: {previous_stock}, requested deduction: {abs(delta)}",
            409,
        )

    inventory.available_quantity = new_stock
    movement = StockMovement(
        product_id=product_id,
        movement_type=movement_type,
        quantity=abs(delta),
        previous_stock=previous_stock,
        new_stock=new_stock,
        reason=reason,
        reference_order_id=reference_order_id,
        created_by=user_id,
    )
    db.session.add(movement)

    if commit:
        db.session.commit()
    else:
        db.session.flush()

    return inventory, movement


def stock_in(data: dict, user_id: int) -> tuple[Inventory, StockMovement]:
    """Record incoming stock for an active product."""
    product_id = parse_positive_int(data.get("product_id"), "product_id")
    quantity = parse_positive_int(data.get("quantity"), "quantity")
    reason = (
        data.get("reason").strip()
        if isinstance(data.get("reason"), str) and data.get("reason").strip()
        else "Incoming stock replenishment"
    )
    if len(reason) > 255:
        raise AppValidationError("reason must be at most 255 characters", 400)

    try:
        return apply_stock_change(
            product_id=product_id,
            movement_type=StockMovement.TYPE_STOCK_IN,
            delta=quantity,
            reason=reason,
            user_id=user_id,
            require_active_product=True,
            commit=True,
        )
    except Exception:
        db.session.rollback()
        raise


def stock_out(data: dict, user_id: int) -> tuple[Inventory, StockMovement]:
    """Record outgoing stock for an active product without allowing negative stock."""
    product_id = parse_positive_int(data.get("product_id"), "product_id")
    quantity = parse_positive_int(data.get("quantity"), "quantity")
    reason = require_non_empty_str(
        data.get("reason") or "Manual outgoing stock", "reason", max_length=255
    )

    try:
        return apply_stock_change(
            product_id=product_id,
            movement_type=StockMovement.TYPE_STOCK_OUT,
            delta=-quantity,
            reason=reason,
            user_id=user_id,
            require_active_product=True,
            commit=True,
        )
    except Exception:
        db.session.rollback()
        raise


def adjust_stock(data: dict, user_id: int) -> tuple[Inventory, StockMovement]:
    """Perform a manual stock adjustment with a mandatory audit reason."""
    product_id = parse_positive_int(data.get("product_id"), "product_id")
    reason = require_non_empty_str(data.get("reason"), "reason", max_length=255)

    has_new_qty = "new_quantity" in data and data.get("new_quantity") is not None
    has_delta = "quantity_change" in data and data.get("quantity_change") is not None
    if not has_new_qty and not has_delta:
        raise AppValidationError(
            "Provide either 'new_quantity' or 'quantity_change' for stock adjustment",
            400,
        )

    try:
        inventory = (
            db.session.query(Inventory)
            .filter(Inventory.product_id == product_id)
            .with_for_update()
            .first()
        )
        product = db.session.get(Product, product_id)
        if not product:
            raise AppValidationError(f"Product {product_id} not found", 404)

        current_qty = inventory.available_quantity if inventory else 0

        if has_new_qty:
            target_qty = parse_non_negative_int(data.get("new_quantity"), "new_quantity")
            delta = target_qty - current_qty
        else:
            raw_delta = data.get("quantity_change")
            if isinstance(raw_delta, bool):
                raise AppValidationError("quantity_change must be an integer", 400)
            try:
                delta = int(raw_delta)
            except (TypeError, ValueError):
                raise AppValidationError("quantity_change must be an integer", 400)

        if delta == 0:
            raise AppValidationError(
                "Adjustment results in no stock quantity change", 400
            )

        return apply_stock_change(
            product_id=product_id,
            movement_type=StockMovement.TYPE_ADJUSTMENT,
            delta=delta,
            reason=reason,
            user_id=user_id,
            require_active_product=False,
            commit=True,
        )
    except Exception:
        db.session.rollback()
        raise
