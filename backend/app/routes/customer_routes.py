"""Customer management routes."""

from flask import Blueprint, request
from sqlalchemy import func, or_

from app.extensions import db
from app.models.customer import Customer
from app.models.order import Order
from app.utils.decorators import active_user_required
from app.utils.responses import paginated_response, success_response
from app.utils.validators import (
    AppValidationError,
    parse_bool_param,
    parse_pagination,
    require_json,
    require_non_empty_str,
    validate_email,
    validate_phone,
)

customer_bp = Blueprint("customers", __name__, url_prefix="/api/customers")


@customer_bp.get("")
@active_user_required()
def list_customers():
    page, per_page = parse_pagination(request.args)
    search = (request.args.get("search") or "").strip()
    is_active = parse_bool_param(request.args.get("is_active"))

    query = Customer.query
    if search:
        like = f"%{search}%"
        query = query.filter(
            or_(
                Customer.customer_name.ilike(like),
                Customer.email.ilike(like),
                Customer.phone.ilike(like),
            )
        )
    if is_active is not None:
        query = query.filter(Customer.is_active.is_(is_active))

    pagination = query.order_by(Customer.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    return paginated_response(pagination)


@customer_bp.post("")
@active_user_required()
def create_customer():
    data = require_json()
    name = require_non_empty_str(
        data.get("customer_name"), "customer_name", max_length=150
    )
    email = validate_email(data.get("email"))
    phone = validate_phone(data.get("phone"))
    address = data.get("address")
    if address is not None and not isinstance(address, str):
        raise AppValidationError("address must be a string", 400)

    if Customer.query.filter_by(email=email).first():
        raise AppValidationError("Customer email already exists", 409)

    customer = Customer(
        customer_name=name,
        email=email,
        phone=phone,
        address=address.strip() if address else None,
        is_active=True,
    )
    db.session.add(customer)
    db.session.commit()
    return success_response(
        data=customer.to_dict(),
        message="Customer created successfully",
        status_code=201,
    )


@customer_bp.get("/<int:customer_id>")
@active_user_required()
def get_customer(customer_id: int):
    customer = db.session.get(Customer, customer_id)
    if not customer:
        raise AppValidationError("Customer not found", 404)

    summary_row = (
        db.session.query(
            func.count(Order.order_id).label("total_orders"),
            func.coalesce(func.sum(Order.total_amount), 0).label("total_spent"),
            func.max(Order.order_date).label("last_order_date"),
        )
        .filter(
            Order.customer_id == customer_id,
            Order.order_status != Order.STATUS_CANCELLED,
        )
        .one()
    )

    recent_orders = (
        Order.query.filter_by(customer_id=customer_id)
        .order_by(Order.order_date.desc(), Order.order_id.desc())
        .limit(20)
        .all()
    )

    data = customer.to_dict()
    data["purchase_summary"] = {
        "total_orders": int(summary_row.total_orders or 0),
        "total_spent": float(summary_row.total_spent or 0),
        "last_order_date": (
            summary_row.last_order_date.isoformat()
            if summary_row.last_order_date
            else None
        ),
    }
    data["order_history"] = [order.to_dict() for order in recent_orders]
    return success_response(data=data)


@customer_bp.put("/<int:customer_id>")
@active_user_required()
def update_customer(customer_id: int):
    customer = db.session.get(Customer, customer_id)
    if not customer:
        raise AppValidationError("Customer not found", 404)

    data = require_json()
    if "customer_name" in data:
        customer.customer_name = require_non_empty_str(
            data.get("customer_name"), "customer_name", max_length=150
        )
    if "email" in data:
        new_email = validate_email(data.get("email"))
        conflict = Customer.query.filter(
            Customer.email == new_email, Customer.customer_id != customer_id
        ).first()
        if conflict:
            raise AppValidationError("Customer email already exists", 409)
        customer.email = new_email
    if "phone" in data:
        customer.phone = validate_phone(data.get("phone"))
    if "address" in data:
        addr = data.get("address")
        if addr is not None and not isinstance(addr, str):
            raise AppValidationError("address must be a string", 400)
        customer.address = addr.strip() if addr else None
    if "is_active" in data:
        if not isinstance(data["is_active"], bool):
            raise AppValidationError("is_active must be a boolean", 400)
        customer.is_active = data["is_active"]

    db.session.commit()
    return success_response(
        data=customer.to_dict(), message="Customer updated successfully"
    )


@customer_bp.delete("/<int:customer_id>")
@active_user_required()
def deactivate_customer(customer_id: int):
    customer = db.session.get(Customer, customer_id)
    if not customer:
        raise AppValidationError("Customer not found", 404)

    customer.is_active = False
    db.session.commit()
    return success_response(
        data=customer.to_dict(),
        message="Customer deactivated successfully (order history preserved)",
    )
