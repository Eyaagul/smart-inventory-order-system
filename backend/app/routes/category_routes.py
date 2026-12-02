"""Category management routes."""

from flask import Blueprint, request

from app.extensions import db
from app.models.category import Category
from app.models.product import Product
from app.utils.decorators import active_user_required
from app.utils.responses import paginated_response, success_response
from app.utils.validators import (
    AppValidationError,
    parse_bool_param,
    parse_pagination,
    parse_positive_int,
    require_json,
    require_non_empty_str,
)

category_bp = Blueprint("categories", __name__, url_prefix="/api/categories")


@category_bp.get("")
@active_user_required()
def list_categories():
    page, per_page = parse_pagination(request.args)
    search = (request.args.get("search") or "").strip()
    is_active = parse_bool_param(request.args.get("is_active"))

    query = Category.query
    if search:
        query = query.filter(Category.category_name.ilike(f"%{search}%"))
    if is_active is not None:
        query = query.filter(Category.is_active.is_(is_active))

    pagination = query.order_by(Category.category_name.asc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    items = [cat.to_dict(include_counts=True) for cat in pagination.items]
    return paginated_response(pagination, items=items)


@category_bp.post("")
@active_user_required()
def create_category():
    data = require_json()
    name = require_non_empty_str(data.get("category_name"), "category_name", max_length=100)
    description = data.get("description")
    if description is not None and not isinstance(description, str):
        raise AppValidationError("description must be a string", 400)

    if Category.query.filter(Category.category_name.ilike(name)).first():
        raise AppValidationError("Category name already exists", 409)

    category = Category(
        category_name=name,
        description=description.strip() if description else None,
        is_active=True,
    )
    db.session.add(category)
    db.session.commit()
    return success_response(
        data=category.to_dict(include_counts=True),
        message="Category created successfully",
        status_code=201,
    )


@category_bp.get("/<int:category_id>")
@active_user_required()
def get_category(category_id: int):
    category = db.session.get(Category, category_id)
    if not category:
        raise AppValidationError("Category not found", 404)
    return success_response(data=category.to_dict(include_counts=True))


@category_bp.put("/<int:category_id>")
@active_user_required()
def update_category(category_id: int):
    category = db.session.get(Category, category_id)
    if not category:
        raise AppValidationError("Category not found", 404)

    data = require_json()
    if "category_name" in data:
        new_name = require_non_empty_str(
            data.get("category_name"), "category_name", max_length=100
        )
        conflict = Category.query.filter(
            Category.category_name.ilike(new_name),
            Category.category_id != category_id,
        ).first()
        if conflict:
            raise AppValidationError("Category name already exists", 409)
        category.category_name = new_name

    if "description" in data:
        desc = data.get("description")
        if desc is not None and not isinstance(desc, str):
            raise AppValidationError("description must be a string", 400)
        category.description = desc.strip() if desc else None

    if "is_active" in data:
        if not isinstance(data["is_active"], bool):
            raise AppValidationError("is_active must be a boolean", 400)
        if not data["is_active"]:
            active_products = Product.query.filter_by(
                category_id=category_id, is_active=True
            ).count()
            if active_products > 0:
                raise AppValidationError(
                    f"Cannot deactivate category while {active_products} active product(s) are assigned to it",
                    409,
                )
        category.is_active = data["is_active"]

    db.session.commit()
    return success_response(
        data=category.to_dict(include_counts=True),
        message="Category updated successfully",
    )


@category_bp.delete("/<int:category_id>")
@active_user_required()
def delete_or_deactivate_category(category_id: int):
    category = db.session.get(Category, category_id)
    if not category:
        raise AppValidationError("Category not found", 404)

    body = request.get_json(silent=True) or {}
    raw_reassign = request.args.get("reassign_to") or body.get("reassign_to")

    active_products_count = Product.query.filter_by(
        category_id=category_id, is_active=True
    ).count()

    if active_products_count > 0:
        if raw_reassign is None:
            raise AppValidationError(
                f"Cannot deactivate category with {active_products_count} active product(s). "
                "Provide reassign_to to safely move products first.",
                409,
            )
        target_id = parse_positive_int(raw_reassign, "reassign_to")
        if target_id == category_id:
            raise AppValidationError(
                "reassign_to must reference a different category", 400
            )
        target_category = db.session.get(Category, target_id)
        if not target_category or not target_category.is_active:
            raise AppValidationError(
                "Target reassignment category not found or inactive", 404
            )
        Product.query.filter_by(category_id=category_id).update(
            {"category_id": target_id}
        )

    category.is_active = False
    db.session.commit()
    return success_response(
        data=category.to_dict(include_counts=True),
        message="Category deactivated successfully",
    )
