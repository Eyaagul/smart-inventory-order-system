"""Flask blueprint registration."""

from flask import Flask


def register_blueprints(app: Flask) -> None:
    """Register all API blueprints under /api prefixes."""
    from app.routes.auth_routes import auth_bp
    from app.routes.category_routes import category_bp
    from app.routes.customer_routes import customer_bp
    from app.routes.dashboard_routes import dashboard_bp
    from app.routes.inventory_routes import inventory_bp
    from app.routes.order_routes import order_bp
    from app.routes.product_routes import product_bp
    from app.routes.report_routes import report_bp
    from app.routes.user_routes import user_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(user_bp)
    app.register_blueprint(category_bp)
    app.register_blueprint(product_bp)
    app.register_blueprint(customer_bp)
    app.register_blueprint(inventory_bp)
    app.register_blueprint(order_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(report_bp)
