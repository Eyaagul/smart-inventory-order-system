"""Dashboard analytics routes."""

from flask import Blueprint, request

from app.services.report_service import (
    get_dashboard_summary,
    get_inventory_report,
    get_sales_report,
    get_top_products_report,
)
from app.utils.decorators import active_user_required
from app.utils.responses import success_response
from app.utils.validators import parse_date_range, parse_positive_int

dashboard_bp = Blueprint("dashboard", __name__, url_prefix="/api/dashboard")


@dashboard_bp.get("/summary")
@active_user_required()
def dashboard_summary():
    summary = get_dashboard_summary()
    return success_response(data=summary)


@dashboard_bp.get("/sales")
@active_user_required()
def dashboard_sales():
    period = (request.args.get("period") or "monthly").strip().lower()
    start_dt, end_dt = parse_date_range(
        request.args.get("start_date"), request.args.get("end_date")
    )
    report = get_sales_report(period=period, start_date=start_dt, end_date=end_dt)
    return success_response(data=report)


@dashboard_bp.get("/top-products")
@active_user_required()
def dashboard_top_products():
    raw_limit = request.args.get("limit", 10)
    limit = min(parse_positive_int(raw_limit, "limit"), 50)
    start_dt, end_dt = parse_date_range(
        request.args.get("start_date"), request.args.get("end_date")
    )
    products = get_top_products_report(
        limit=limit, start_date=start_dt, end_date=end_dt
    )
    return success_response(data=products)


@dashboard_bp.get("/low-stock")
@active_user_required()
def dashboard_low_stock():
    inventory_data = get_inventory_report()
    return success_response(
        data={
            "low_stock_products": inventory_data["low_stock_products"],
            "category_distribution": inventory_data["category_distribution"],
            "valuation": inventory_data["valuation"],
        }
    )
