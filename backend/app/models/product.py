"""Product model with SKU uniqueness, pricing, and reorder threshold."""

from app.extensions import db
from app.models import utc_now


class Product(db.Model):
    __tablename__ = "products"
    __table_args__ = (
        db.CheckConstraint("purchase_price >= 0", name="chk_products_purchase_price"),
        db.CheckConstraint("selling_price >= 0", name="chk_products_selling_price"),
        db.CheckConstraint("reorder_level >= 0", name="chk_products_reorder_level"),
    )

    product_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    category_id = db.Column(
        db.Integer,
        db.ForeignKey("categories.category_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
        index=True,
    )
    sku = db.Column(db.String(64), unique=True, nullable=False, index=True)
    product_name = db.Column(db.String(150), nullable=False, index=True)
    description = db.Column(db.Text, nullable=True)
    purchase_price = db.Column(db.Numeric(12, 2), nullable=False)
    selling_price = db.Column(db.Numeric(12, 2), nullable=False)
    reorder_level = db.Column(db.Integer, nullable=False, default=10)
    is_active = db.Column(db.Boolean, nullable=False, default=True, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    updated_at = db.Column(db.DateTime, nullable=False, default=utc_now, onupdate=utc_now)

    category = db.relationship("Category", back_populates="products")
    inventory = db.relationship(
        "Inventory", back_populates="product", uselist=False, cascade="all, delete-orphan"
    )
    order_items = db.relationship("OrderItem", back_populates="product", lazy="dynamic")
    stock_movements = db.relationship("StockMovement", back_populates="product", lazy="dynamic")

    def stock_status(self) -> str:
        """Compute stock status from linked inventory and reorder_level."""
        qty = self.inventory.available_quantity if self.inventory else 0
        if qty <= 0:
            return "Out of Stock"
        if qty <= self.reorder_level:
            return "Low Stock"
        return "In Stock"

    def to_dict(self) -> dict:
        available_qty = self.inventory.available_quantity if self.inventory else 0
        return {
            "product_id": self.product_id,
            "category_id": self.category_id,
            "category_name": self.category.category_name if self.category else None,
            "sku": self.sku,
            "product_name": self.product_name,
            "description": self.description,
            "purchase_price": float(self.purchase_price),
            "selling_price": float(self.selling_price),
            "reorder_level": self.reorder_level,
            "available_quantity": available_qty,
            "stock_status": self.stock_status(),
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
