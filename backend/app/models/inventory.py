"""Inventory model maintaining 1-to-1 non-negative stock levels per product."""

from app.extensions import db
from app.models import utc_now


class Inventory(db.Model):
    __tablename__ = "inventory"
    __table_args__ = (
        db.CheckConstraint("available_quantity >= 0", name="chk_inventory_non_negative"),
    )

    inventory_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    product_id = db.Column(
        db.Integer,
        db.ForeignKey("products.product_id", ondelete="RESTRICT", onupdate="CASCADE"),
        unique=True,
        nullable=False,
    )
    available_quantity = db.Column(db.Integer, nullable=False, default=0)
    updated_at = db.Column(db.DateTime, nullable=False, default=utc_now, onupdate=utc_now)

    product = db.relationship("Product", back_populates="inventory")

    def to_dict(self) -> dict:
        reorder_level = self.product.reorder_level if self.product else 0
        if self.available_quantity <= 0:
            status = "Out of Stock"
        elif self.available_quantity <= reorder_level:
            status = "Low Stock"
        else:
            status = "In Stock"

        return {
            "inventory_id": self.inventory_id,
            "product_id": self.product_id,
            "product_name": self.product.product_name if self.product else None,
            "sku": self.product.sku if self.product else None,
            "category_id": self.product.category_id if self.product else None,
            "category_name": (
                self.product.category.category_name
                if self.product and self.product.category
                else None
            ),
            "available_quantity": self.available_quantity,
            "reorder_level": reorder_level,
            "stock_status": status,
            "is_active": self.product.is_active if self.product else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
