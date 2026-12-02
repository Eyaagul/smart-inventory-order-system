"""Inventory management and stock movement history routes."""

from flask import Blueprint, g, request
from sqlalchemy import or_

from app.models.inventory import Inventory
from app.models.product import Product
from app.models.stock_movement import StockMovement
from app.services.inventory_service import adjust_stock, stock_in, stock_out
from app.utils.decorators import active_user_required
from app.utils.responses import paginated_response, success_response
from app.utils.validators import (
    AppValidationError,
    parse_bool_param,
    parse_date_range,
    parse_pagination,
    parse_positive_int,
    require_json,
)

inventory_bp = Blueprint("inventory", __name__, url_prefix="/api/inventory")


@inventory_bp.get("")
@active_user_required()
def list_inventory():
    page, per_page = parse_pagination(request.args)
    search = (request.args.get("search") or "").strip()
    stock_status = (request.args.get("stock_status") or "").strip().lower()
    category_id = request.args.get("category_id")
    is_active = parse_bool_param(request.args.get("is_active"))

    query = Inventory.query.join(Product, Product.product_id == Inventory.product_id)

    if search:
        like = f"%{search}%"
        query = query.filter(
            or_(Product.product_name.ilike(like), Product.sku.ilike(like))
        )
    if category_id:
        cid = parse_positive_int(category_id, "category_id")
        query = query.filter(Product.category_id == cid)
    if is_active is not None:
        query = query.filter(Product.is_active.is_(is_active))

    if stock_status == "in_stock":
        query = query.filter(Inventory.available_quantity > Product.reorder_level)
    elif stock_status == "low_stock":
        query = query.filter(
            Inventory.available_quantity > 0,
            Inventory.available_quantity <= Product.reorder_level,
        )
    elif stock_status == "out_of_stock":
        query = query.filter(Inventory.available_quantity <= 0)
    elif stock_status:
        raise AppValidationError(
            "stock_status must be one of: in_stock, low_stock, out_of_stock", 400
        )

    pagination = query.order_by(Inventory.available_quantity.asc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    return paginated_response(pagination)


@inventory_bp.post("/stock-in")
@active_user_required()
def handle_stock_in():
    data = require_json()
    inventory, movement = stock_in(data, g.current_user.user_id)
    return success_response(
        data={
            "inventory": inventory.to_dict(),
            "movement": movement.to_dict(),
        },
        message="Incoming stock recorded successfully",
        status_code=200,
    )


@inventory_bp.post("/stock-out")
@active_user_required()
def handle_stock_out():
    data = require_json()
    inventory, movement = stock_out(data, g.current_user.user_id)
    return success_response(
        data={
            "inventory": inventory.to_dict(),
            "movement": movement.to_dict(),
        },
        message="Outgoing stock recorded successfully",
        status_code=200,
    )


@inventory_bp.post("/adjustment")
@active_user_required()
def handle_adjustment():
    data = require_json()
    inventory, movement = adjust_stock(data, g.current_user.user_id)
    return success_response(
        data={
            "inventory": inventory.to_dict(),
            "movement": movement.to_dict(),
        },
        message="Stock adjustment recorded successfully",
        status_code=200,
    )


@inventory_bp.get("/movements")
@active_user_required()
def list_movements():
    page, per_page = parse_pagination(request.args)
    product_id = request.args.get("product_id")
    movement_type = (request.args.get("movement_type") or "").strip().upper()
    start_dt, end_dt = parse_date_range(
        request.args.get("start_date"), request.args.get("end_date")
    )

    query = StockMovement.query
    if product_id:
        pid = parse_positive_int(product_id, "product_id")
        query = query.filter(StockMovement.product_id == pid)
    if movement_type:
        if movement_type not in StockMovement.VALID_TYPES:
            raise AppValidationError(
                f"movement_type must be one of: {', '.join(StockMovement.VALID_TYPES)}",
                400,
            )
        query = query.filter(StockMovement.movement_type == movement_type)
    if start_dt:
        query = query.filter(StockMovement.created_at >= start_dt)
    if end_dt:
        query = query.filter(StockMovement.created_at <= end_dt)

    pagination = query.order_by(
        StockMovement.created_at.desc(), StockMovement.movement_id.desc()
    ).paginate(page=page, per_page=per_page, error_out=False)
    return paginated_response(pagination)
