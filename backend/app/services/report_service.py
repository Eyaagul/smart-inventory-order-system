"""SQL-aggregated reporting and dashboard analytics service."""

from datetime import datetime

from sqlalchemy import case, func

from app.extensions import db
from app.models.category import Category
from app.models.customer import Customer
from app.models.inventory import Inventory
from app.models.order import Order
from app.models.order_item import OrderItem
from app.models.product import Product
from app.models.stock_movement import StockMovement
from app.utils.validators import AppValidationError


def _date_bucket_expr(column, period: str):
    """Return a dialect-compatible SQL expression for date grouping."""
    dialect = db.engine.dialect.name
    if dialect == "sqlite":
        formats = {
            "daily": "%Y-%m-%d",
            "weekly": "%Y-W%W",
            "monthly": "%Y-%m",
            "yearly": "%Y",
        }
        return func.strftime(formats[period], column)

    formats = {
        "daily": "%Y-%m-%d",
        "weekly": "%x-W%v",
        "monthly": "%Y-%m",
        "yearly": "%Y",
    }
    return func.date_format(column, formats[period])


def get_dashboard_summary() -> dict:
    """Compute live KPI totals and recent activity lists from the database."""
    total_products = db.session.query(func.count(Product.product_id)).filter(
        Product.is_active.is_(True)
    ).scalar() or 0

    total_available_stock = (
        db.session.query(func.coalesce(func.sum(Inventory.available_quantity), 0))
        .join(Product, Product.product_id == Inventory.product_id)
        .filter(Product.is_active.is_(True))
        .scalar()
        or 0
    )

    total_customers = db.session.query(func.count(Customer.customer_id)).filter(
        Customer.is_active.is_(True)
    ).scalar() or 0

    total_orders = db.session.query(func.count(Order.order_id)).scalar() or 0

    total_sales = (
        db.session.query(func.coalesce(func.sum(Order.total_amount), 0))
        .filter(Order.order_status != Order.STATUS_CANCELLED)
        .scalar()
        or 0
    )

    pending_orders = (
        db.session.query(func.count(Order.order_id))
        .filter(Order.order_status == Order.STATUS_PENDING)
        .scalar()
        or 0
    )

    low_stock_count = (
        db.session.query(func.count(Inventory.inventory_id))
        .join(Product, Product.product_id == Inventory.product_id)
        .filter(
            Product.is_active.is_(True),
            Inventory.available_quantity <= Product.reorder_level,
        )
        .scalar()
        or 0
    )

    recent_orders = (
        Order.query.order_by(Order.order_date.desc(), Order.order_id.desc())
        .limit(5)
        .all()
    )

    low_stock_alerts = (
        db.session.query(Inventory)
        .join(Product, Product.product_id == Inventory.product_id)
        .filter(
            Product.is_active.is_(True),
            Inventory.available_quantity <= Product.reorder_level,
        )
        .order_by(Inventory.available_quantity.asc())
        .limit(10)
        .all()
    )

    recent_products = (
        Product.query.filter_by(is_active=True)
        .order_by(Product.created_at.desc(), Product.product_id.desc())
        .limit(5)
        .all()
    )

    recent_movements = (
        StockMovement.query.order_by(
            StockMovement.created_at.desc(), StockMovement.movement_id.desc()
        )
        .limit(10)
        .all()
    )

    return {
        "kpis": {
            "total_products": int(total_products),
            "total_available_stock": int(total_available_stock),
            "total_customers": int(total_customers),
            "total_orders": int(total_orders),
            "total_sales": float(total_sales),
            "pending_orders": int(pending_orders),
            "low_stock_products": int(low_stock_count),
        },
        "recent_orders": [o.to_dict() for o in recent_orders],
        "low_stock_alerts": [inv.to_dict() for inv in low_stock_alerts],
        "recently_added_products": [p.to_dict() for p in recent_products],
        "recent_movements": [m.to_dict() for m in recent_movements],
    }


def get_sales_report(
    period: str = "monthly",
    start_date: datetime | None = None,
    end_date: datetime | None = None,
) -> dict:
    """Return SQL-aggregated sales trend and order status distribution."""
    if period not in ("daily", "weekly", "monthly", "yearly"):
        raise AppValidationError(
            "period must be one of: daily, weekly, monthly, yearly", 400
        )

    bucket_col = _date_bucket_expr(Order.order_date, period).label("period")

    sales_query = db.session.query(
        bucket_col,
        func.count(Order.order_id).label("order_count"),
        func.coalesce(func.sum(Order.total_amount), 0).label("total_sales"),
    ).filter(Order.order_status != Order.STATUS_CANCELLED)

    status_query = db.session.query(
        Order.order_status,
        func.count(Order.order_id).label("order_count"),
        func.coalesce(func.sum(Order.total_amount), 0).label("total_amount"),
    )

    if start_date:
        sales_query = sales_query.filter(Order.order_date >= start_date)
        status_query = status_query.filter(Order.order_date >= start_date)
    if end_date:
        sales_query = sales_query.filter(Order.order_date <= end_date)
        status_query = status_query.filter(Order.order_date <= end_date)

    sales_rows = sales_query.group_by(bucket_col).order_by(bucket_col.asc()).all()
    status_rows = status_query.group_by(Order.order_status).all()

    total_revenue = sum(float(row.total_sales or 0) for row in sales_rows)
    total_non_cancelled = sum(int(row.order_count or 0) for row in sales_rows)

    return {
        "period": period,
        "summary": {
            "total_revenue": round(total_revenue, 2),
            "total_orders": total_non_cancelled,
        },
        "series": [
            {
                "period": row.period,
                "order_count": int(row.order_count or 0),
                "total_sales": float(row.total_sales or 0),
            }
            for row in sales_rows
        ],
        "order_status_summary": [
            {
                "order_status": row.order_status,
                "order_count": int(row.order_count or 0),
                "total_amount": float(row.total_amount or 0),
            }
            for row in status_rows
        ],
    }


def get_top_products_report(
    limit: int = 10,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
) -> list[dict]:
    """Return top-selling products aggregated in SQL, excluding cancelled orders."""
    query = (
        db.session.query(
            Product.product_id,
            Product.sku,
            Product.product_name,
            Category.category_name,
            func.coalesce(func.sum(OrderItem.quantity), 0).label("units_sold"),
            func.coalesce(func.sum(OrderItem.subtotal), 0).label("total_revenue"),
            func.count(func.distinct(Order.order_id)).label("order_count"),
        )
        .join(OrderItem, OrderItem.product_id == Product.product_id)
        .join(Order, Order.order_id == OrderItem.order_id)
        .join(Category, Category.category_id == Product.category_id)
        .filter(Order.order_status != Order.STATUS_CANCELLED)
    )

    if start_date:
        query = query.filter(Order.order_date >= start_date)
    if end_date:
        query = query.filter(Order.order_date <= end_date)

    rows = (
        query.group_by(
            Product.product_id,
            Product.sku,
            Product.product_name,
            Category.category_name,
        )
        .order_by(func.sum(OrderItem.quantity).desc(), func.sum(OrderItem.subtotal).desc())
        .limit(limit)
        .all()
    )

    return [
        {
            "product_id": row.product_id,
            "sku": row.sku,
            "product_name": row.product_name,
            "category_name": row.category_name,
            "units_sold": int(row.units_sold or 0),
            "total_revenue": float(row.total_revenue or 0),
            "order_count": int(row.order_count or 0),
        }
        for row in rows
    ]


def get_inventory_report() -> dict:
    """Compute inventory valuation, category distribution, and low-stock products."""
    valuation_row = (
        db.session.query(
            func.count(Product.product_id).label("active_products"),
            func.coalesce(func.sum(Inventory.available_quantity), 0).label("total_units"),
            func.coalesce(
                func.sum(Inventory.available_quantity * Product.purchase_price), 0
            ).label("total_cost_value"),
            func.coalesce(
                func.sum(Inventory.available_quantity * Product.selling_price), 0
            ).label("total_retail_value"),
            func.coalesce(
                func.sum(case((Inventory.available_quantity == 0, 1), else_=0)), 0
            ).label("out_of_stock_count"),
            func.coalesce(
                func.sum(
                    case(
                        (
                            (Inventory.available_quantity > 0)
                            & (Inventory.available_quantity <= Product.reorder_level),
                            1,
                        ),
                        else_=0,
                    )
                ),
                0,
            ).label("low_stock_count"),
        )
        .join(Inventory, Inventory.product_id == Product.product_id)
        .filter(Product.is_active.is_(True))
        .one()
    )

    category_rows = (
        db.session.query(
            Category.category_id,
            Category.category_name,
            func.count(Product.product_id).label("product_count"),
            func.coalesce(func.sum(Inventory.available_quantity), 0).label("total_units"),
            func.coalesce(
                func.sum(Inventory.available_quantity * Product.purchase_price), 0
            ).label("cost_value"),
            func.coalesce(
                func.sum(Inventory.available_quantity * Product.selling_price), 0
            ).label("retail_value"),
        )
        .join(Product, Product.category_id == Category.category_id)
        .join(Inventory, Inventory.product_id == Product.product_id)
        .filter(Product.is_active.is_(True))
        .group_by(Category.category_id, Category.category_name)
        .order_by(func.sum(Inventory.available_quantity).desc())
        .all()
    )

    low_stock_items = (
        db.session.query(Inventory)
        .join(Product, Product.product_id == Inventory.product_id)
        .filter(
            Product.is_active.is_(True),
            Inventory.available_quantity <= Product.reorder_level,
        )
        .order_by(Inventory.available_quantity.asc())
        .all()
    )

    return {
        "valuation": {
            "active_products": int(valuation_row.active_products or 0),
            "total_units": int(valuation_row.total_units or 0),
            "total_cost_value": float(valuation_row.total_cost_value or 0),
            "total_retail_value": float(valuation_row.total_retail_value or 0),
            "out_of_stock_count": int(valuation_row.out_of_stock_count or 0),
            "low_stock_count": int(valuation_row.low_stock_count or 0),
        },
        "category_distribution": [
            {
                "category_id": row.category_id,
                "category_name": row.category_name,
                "product_count": int(row.product_count or 0),
                "total_units": int(row.total_units or 0),
                "cost_value": float(row.cost_value or 0),
                "retail_value": float(row.retail_value or 0),
            }
            for row in category_rows
        ],
        "low_stock_products": [inv.to_dict() for inv in low_stock_items],
    }


def get_customer_purchases_report(
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    limit: int = 50,
) -> list[dict]:
    """Return SQL-aggregated customer purchase history within an optional date range."""
    order_join_cond = (Order.customer_id == Customer.customer_id) & (
        Order.order_status != Order.STATUS_CANCELLED
    )
    if start_date:
        order_join_cond = order_join_cond & (Order.order_date >= start_date)
    if end_date:
        order_join_cond = order_join_cond & (Order.order_date <= end_date)

    rows = (
        db.session.query(
            Customer.customer_id,
            Customer.customer_name,
            Customer.email,
            Customer.phone,
            func.count(Order.order_id).label("order_count"),
            func.coalesce(func.sum(Order.total_amount), 0).label("total_spent"),
            func.max(Order.order_date).label("last_order_date"),
        )
        .outerjoin(Order, order_join_cond)
        .group_by(
            Customer.customer_id,
            Customer.customer_name,
            Customer.email,
            Customer.phone,
        )
        .order_by(func.coalesce(func.sum(Order.total_amount), 0).desc())
        .limit(limit)
        .all()
    )

    return [
        {
            "customer_id": row.customer_id,
            "customer_name": row.customer_name,
            "email": row.email,
            "phone": row.phone,
            "order_count": int(row.order_count or 0),
            "total_spent": float(row.total_spent or 0),
            "last_order_date": (
                row.last_order_date.isoformat() if row.last_order_date else None
            ),
        }
        for row in rows
    ]
