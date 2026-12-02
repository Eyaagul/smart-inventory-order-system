"""StockMovement model providing an immutable audit trail of all stock changes."""

from app.extensions import db
from app.models import utc_now


class StockMovement(db.Model):
    __tablename__ = "stock_movements"
    __table_args__ = (
        db.CheckConstraint("previous_stock >= 0", name="chk_stock_movements_prev"),
        db.CheckConstraint("new_stock >= 0", name="chk_stock_movements_new"),
    )

    TYPE_STOCK_IN = "STOCK_IN"
    TYPE_STOCK_OUT = "STOCK_OUT"
    TYPE_SALE = "SALE"
    TYPE_SALE_RETURN = "SALE_RETURN"
    TYPE_ADJUSTMENT = "ADJUSTMENT"
    VALID_TYPES = (
        TYPE_STOCK_IN,
        TYPE_STOCK_OUT,
        TYPE_SALE,
        TYPE_SALE_RETURN,
        TYPE_ADJUSTMENT,
    )

    movement_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    product_id = db.Column(
        db.Integer,
        db.ForeignKey("products.product_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
        index=True,
    )
    movement_type = db.Column(
        db.Enum(*VALID_TYPES, name="movement_type_enum"),
        nullable=False,
        index=True,
    )
    quantity = db.Column(db.Integer, nullable=False)
    previous_stock = db.Column(db.Integer, nullable=False)
    new_stock = db.Column(db.Integer, nullable=False)
    reason = db.Column(db.String(255), nullable=False)
    reference_order_id = db.Column(
        db.Integer,
        db.ForeignKey("orders.order_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=True,
        index=True,
    )
    created_by = db.Column(
        db.Integer,
        db.ForeignKey("users.user_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
        index=True,
    )
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now, index=True)

    product = db.relationship("Product", back_populates="stock_movements")
    reference_order = db.relationship("Order", back_populates="stock_movements")
    creator = db.relationship("User", back_populates="stock_movements")

    def to_dict(self) -> dict:
        return {
            "movement_id": self.movement_id,
            "product_id": self.product_id,
            "product_name": self.product.product_name if self.product else None,
            "sku": self.product.sku if self.product else None,
            "movement_type": self.movement_type,
            "quantity": self.quantity,
            "previous_stock": self.previous_stock,
            "new_stock": self.new_stock,
            "reason": self.reason,
            "reference_order_id": self.reference_order_id,
            "reference_order_number": (
                self.reference_order.order_number if self.reference_order else None
            ),
            "created_by": self.created_by,
            "created_by_username": self.creator.username if self.creator else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
