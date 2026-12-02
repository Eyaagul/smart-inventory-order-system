"""Order processing and lifecycle management routes."""

from flask import Blueprint, g, request
from sqlalchemy import or_

from app.extensions import db
from app.models.customer import Customer
from app.models.order import Order
from app.models.stock_movement import StockMovement
from app.services.order_service import cancel_order, create_order, update_order_status
from app.utils.decorators import active_user_required
from app.utils.responses import paginated_response, success_response
from app.utils.validators import (
    AppValidationError,
    parse_date_range,
    parse_pagination,
    parse_positive_int,
    require_json,
    require_non_empty_str,
)

order_bp = Blueprint("orders", __name__, url_prefix="/api/orders")


@order_bp.get("")
@active_user_required()
def list_orders():
    page, per_page = parse_pagination(request.args)
    status = (request.args.get("order_status") or "").strip()
    customer_id = request.args.get("customer_id")
    search = (request.args.get("search") or "").strip()
    start_dt, end_dt = parse_date_range(
        request.args.get("start_date"), request.args.get("end_date")
    )

    query = Order.query.join(Customer, Customer.customer_id == Order.customer_id)

    if status:
        if status not in Order.VALID_STATUSES:
            raise AppValidationError(
                f"order_status must be one of: {', '.join(Order.VALID_STATUSES)}", 400
            )
        query = query.filter(Order.order_status == status)
    if customer_id:
        cid = parse_positive_int(customer_id, "customer_id")
        query = query.filter(Order.customer_id == cid)
    if search:
        like = f"%{search}%"
        query = query.filter(
            or_(Order.order_number.ilike(like), Customer.customer_name.ilike(like))
        )
    if start_dt:
        query = query.filter(Order.order_date >= start_dt)
    if end_dt:
        query = query.filter(Order.order_date <= end_dt)

    pagination = query.order_by(
        Order.order_date.desc(), Order.order_id.desc()
    ).paginate(page=page, per_page=per_page, error_out=False)
    return paginated_response(pagination)


@order_bp.post("")
@active_user_required()
def handle_create_order():
    data = require_json()
    order = create_order(data, g.current_user.user_id)
    return success_response(
        data=order.to_dict(include_items=True),
        message="Order created successfully",
        status_code=201,
    )


@order_bp.get("/<int:order_id>")
@active_user_required()
def get_order(order_id: int):
    order = db.session.get(Order, order_id)
    if not order:
        raise AppValidationError("Order not found", 404)

    data = order.to_dict(include_items=True)
    movements = (
        StockMovement.query.filter_by(reference_order_id=order_id)
        .order_by(StockMovement.created_at.asc())
        .all()
    )
    data["stock_movements"] = [m.to_dict() for m in movements]
    return success_response(data=data)


@order_bp.patch("/<int:order_id>/status")
@active_user_required()
def handle_update_status(order_id: int):
    data = require_json()
    new_status = require_non_empty_str(data.get("order_status"), "order_status")
    order = update_order_status(order_id, new_status, g.current_user.user_id)
    return success_response(
        data=order.to_dict(include_items=True),
        message=f"Order status updated to '{order.order_status}'",
    )


@order_bp.post("/<int:order_id>/cancel")
@active_user_required()
def handle_cancel_order(order_id: int):
    body = request.get_json(silent=True) or {}
    reason = body.get("reason") if isinstance(body, dict) else None
    order = cancel_order(order_id, g.current_user.user_id, reason=reason)
    return success_response(
        data=order.to_dict(include_items=True),
        message="Order cancelled and stock restored successfully",
    )
