"""Order model representing customer sales orders and lifecycle states."""

from app.extensions import db
from app.models import utc_now


class Order(db.Model):
    __tablename__ = "orders"
    __table_args__ = (
        db.CheckConstraint("total_amount >= 0", name="chk_orders_total_amount"),
    )

    STATUS_PENDING = "Pending"
    STATUS_PROCESSING = "Processing"
    STATUS_COMPLETED = "Completed"
    STATUS_CANCELLED = "Cancelled"
    VALID_STATUSES = (STATUS_PENDING, STATUS_PROCESSING, STATUS_COMPLETED, STATUS_CANCELLED)
    CANCELLABLE_STATUSES = (STATUS_PENDING, STATUS_PROCESSING)

    order_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    customer_id = db.Column(
        db.Integer,
        db.ForeignKey("customers.customer_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
        index=True,
    )
    order_number = db.Column(db.String(40), unique=True, nullable=False, index=True)
    order_date = db.Column(db.DateTime, nullable=False, default=utc_now, index=True)
    total_amount = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    order_status = db.Column(
        db.Enum(
            STATUS_PENDING,
            STATUS_PROCESSING,
            STATUS_COMPLETED,
            STATUS_CANCELLED,
            name="order_status_enum",
        ),
        nullable=False,
        default=STATUS_PENDING,
        index=True,
    )
    created_by = db.Column(
        db.Integer,
        db.ForeignKey("users.user_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
        index=True,
    )
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)

    customer = db.relationship("Customer", back_populates="orders")
    creator = db.relationship("User", back_populates="orders")
    items = db.relationship(
        "OrderItem", back_populates="order", cascade="all, delete-orphan", lazy="selectin"
    )
    stock_movements = db.relationship(
        "StockMovement", back_populates="reference_order", lazy="dynamic"
    )

    def to_dict(self, include_items: bool = False) -> dict:
        data = {
            "order_id": self.order_id,
            "customer_id": self.customer_id,
            "customer_name": self.customer.customer_name if self.customer else None,
            "customer_email": self.customer.email if self.customer else None,
            "order_number": self.order_number,
            "order_date": self.order_date.isoformat() if self.order_date else None,
            "total_amount": float(self.total_amount),
            "order_status": self.order_status,
            "created_by": self.created_by,
            "created_by_username": self.creator.username if self.creator else None,
            "item_count": len(self.items) if self.items is not None else 0,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if include_items:
            data["items"] = [item.to_dict() for item in self.items]
        return data
