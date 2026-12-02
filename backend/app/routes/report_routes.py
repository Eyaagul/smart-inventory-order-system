"""Business reports and SQL analytics routes."""

from flask import Blueprint, request

from app.services.report_service import (
    get_customer_purchases_report,
    get_inventory_report,
    get_sales_report,
    get_top_products_report,
)
from app.utils.decorators import active_user_required
from app.utils.responses import success_response
from app.utils.validators import parse_date_range, parse_positive_int

report_bp = Blueprint("reports", __name__, url_prefix="/api/reports")


@report_bp.get("/sales")
@active_user_required()
def report_sales():
    period = (request.args.get("period") or "monthly").strip().lower()
    start_dt, end_dt = parse_date_range(
        request.args.get("start_date"), request.args.get("end_date")
    )
    data = get_sales_report(period=period, start_date=start_dt, end_date=end_dt)
    return success_response(data=data)


@report_bp.get("/inventory")
@active_user_required()
def report_inventory():
    data = get_inventory_report()
    return success_response(data=data)


@report_bp.get("/top-products")
@active_user_required()
def report_top_products():
    raw_limit = request.args.get("limit", 10)
    limit = min(parse_positive_int(raw_limit, "limit"), 100)
    start_dt, end_dt = parse_date_range(
        request.args.get("start_date"), request.args.get("end_date")
    )
    data = get_top_products_report(limit=limit, start_date=start_dt, end_date=end_dt)
    return success_response(data=data)


@report_bp.get("/customer-purchases")
@active_user_required()
def report_customer_purchases():
    raw_limit = request.args.get("limit", 50)
    limit = min(parse_positive_int(raw_limit, "limit"), 200)
    start_dt, end_dt = parse_date_range(
        request.args.get("start_date"), request.args.get("end_date")
    )
    data = get_customer_purchases_report(
        start_date=start_dt, end_date=end_dt, limit=limit
    )
    return success_response(data=data)
