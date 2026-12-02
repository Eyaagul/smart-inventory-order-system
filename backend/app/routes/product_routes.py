"""Product management routes."""

from flask import Blueprint, g, request
from sqlalchemy import or_

from app.extensions import db
from app.models.category import Category
from app.models.inventory import Inventory
from app.models.product import Product
from app.models.stock_movement import StockMovement
from app.utils.decorators import active_user_required
from app.utils.responses import paginated_response, success_response
from app.utils.validators import (
    AppValidationError,
    parse_bool_param,
    parse_non_negative_decimal,
    parse_non_negative_int,
    parse_pagination,
    parse_positive_int,
    require_json,
    require_non_empty_str,
)

product_bp = Blueprint("products", __name__, url_prefix="/api/products")


@product_bp.get("")
@active_user_required()
def list_products():
    page, per_page = parse_pagination(request.args)
    search = (request.args.get("search") or "").strip()
    category_id = request.args.get("category_id")
    is_active = parse_bool_param(request.args.get("is_active"))
    availability = (request.args.get("availability") or "").strip().lower()
    sort_by = (request.args.get("sort_by") or "created_at").strip()
    sort_dir = (request.args.get("sort_dir") or "desc").strip().lower()

    query = Product.query.outerjoin(Inventory, Inventory.product_id == Product.product_id)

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

    if availability == "in_stock":
        query = query.filter(Inventory.available_quantity > Product.reorder_level)
    elif availability == "low_stock":
        query = query.filter(
            Inventory.available_quantity > 0,
            Inventory.available_quantity <= Product.reorder_level,
        )
    elif availability == "out_of_stock":
        query = query.filter(Inventory.available_quantity <= 0)
    elif availability:
        raise AppValidationError(
            "availability must be one of: in_stock, low_stock, out_of_stock", 400
        )

    sort_map = {
        "created_at": Product.created_at,
        "product_name": Product.product_name,
        "sku": Product.sku,
        "selling_price": Product.selling_price,
        "available_quantity": Inventory.available_quantity,
    }
    sort_col = sort_map.get(sort_by, Product.created_at)
    order_clause = sort_col.asc() if sort_dir == "asc" else sort_col.desc()

    pagination = query.order_by(order_clause, Product.product_id.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    return paginated_response(pagination)


@product_bp.post("")
@active_user_required()
def create_product():
    data = require_json()
    category_id = parse_positive_int(data.get("category_id"), "category_id")
    sku = require_non_empty_str(data.get("sku"), "sku", max_length=64).upper()
    product_name = require_non_empty_str(
        data.get("product_name"), "product_name", max_length=150
    )
    description = data.get("description")
    if description is not None and not isinstance(description, str):
        raise AppValidationError("description must be a string", 400)

    purchase_price = parse_non_negative_decimal(
        data.get("purchase_price"), "purchase_price"
    )
    selling_price = parse_non_negative_decimal(
        data.get("selling_price"), "selling_price"
    )
    reorder_level = parse_non_negative_int(
        data.get("reorder_level", 10), "reorder_level"
    )
    initial_stock = parse_non_negative_int(
        data.get("initial_stock", 0), "initial_stock"
    )

    category = db.session.get(Category, category_id)
    if not category or not category.is_active:
        raise AppValidationError("Category not found or inactive", 404)

    if Product.query.filter_by(sku=sku).first():
        raise AppValidationError(f"SKU '{sku}' already exists", 409)

    try:
        product = Product(
            category_id=category_id,
            sku=sku,
            product_name=product_name,
            description=description.strip() if description else None,
            purchase_price=purchase_price,
            selling_price=selling_price,
            reorder_level=reorder_level,
            is_active=bool(data.get("is_active", True)),
        )
        db.session.add(product)
        db.session.flush()

        inventory = Inventory(
            product_id=product.product_id,
            available_quantity=initial_stock,
        )
        db.session.add(inventory)

        if initial_stock > 0:
            movement = StockMovement(
                product_id=product.product_id,
                movement_type=StockMovement.TYPE_STOCK_IN,
                quantity=initial_stock,
                previous_stock=0,
                new_stock=initial_stock,
                reason="Initial stock on product creation",
                created_by=g.current_user.user_id,
            )
            db.session.add(movement)

        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    return success_response(
        data=product.to_dict(),
        message="Product created successfully",
        status_code=201,
    )


@product_bp.get("/<int:product_id>")
@active_user_required()
def get_product(product_id: int):
    product = db.session.get(Product, product_id)
    if not product:
        raise AppValidationError("Product not found", 404)
    return success_response(data=product.to_dict())


@product_bp.put("/<int:product_id>")
@active_user_required()
def update_product(product_id: int):
    product = db.session.get(Product, product_id)
    if not product:
        raise AppValidationError("Product not found", 404)

    data = require_json()
    if "category_id" in data:
        cid = parse_positive_int(data.get("category_id"), "category_id")
        category = db.session.get(Category, cid)
        if not category or not category.is_active:
            raise AppValidationError("Category not found or inactive", 404)
        product.category_id = cid

    if "sku" in data:
        new_sku = require_non_empty_str(data.get("sku"), "sku", max_length=64).upper()
        conflict = Product.query.filter(
            Product.sku == new_sku, Product.product_id != product_id
        ).first()
        if conflict:
            raise AppValidationError(f"SKU '{new_sku}' already exists", 409)
        product.sku = new_sku

    if "product_name" in data:
        product.product_name = require_non_empty_str(
            data.get("product_name"), "product_name", max_length=150
        )

    if "description" in data:
        desc = data.get("description")
        if desc is not None and not isinstance(desc, str):
            raise AppValidationError("description must be a string", 400)
        product.description = desc.strip() if desc else None

    if "purchase_price" in data:
        product.purchase_price = parse_non_negative_decimal(
            data.get("purchase_price"), "purchase_price"
        )

    if "selling_price" in data:
        product.selling_price = parse_non_negative_decimal(
            data.get("selling_price"), "selling_price"
        )

    if "reorder_level" in data:
        product.reorder_level = parse_non_negative_int(
            data.get("reorder_level"), "reorder_level"
        )

    if "is_active" in data:
        if not isinstance(data["is_active"], bool):
            raise AppValidationError("is_active must be a boolean", 400)
        product.is_active = data["is_active"]

    db.session.commit()
    return success_response(
        data=product.to_dict(), message="Product updated successfully"
    )


@product_bp.delete("/<int:product_id>")
@active_user_required()
def deactivate_product(product_id: int):
    """Soft-deactivate product so historical orders and movements remain intact."""
    product = db.session.get(Product, product_id)
    if not product:
        raise AppValidationError("Product not found", 404)

    product.is_active = False
    db.session.commit()
    return success_response(
        data=product.to_dict(),
        message="Product deactivated successfully (historical records preserved)",
    )
