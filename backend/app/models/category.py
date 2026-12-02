"""Category model for product classification."""

from app.extensions import db
from app.models import utc_now


class Category(db.Model):
    __tablename__ = "categories"

    category_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    category_name = db.Column(db.String(100), unique=True, nullable=False, index=True)
    description = db.Column(db.Text, nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)

    products = db.relationship("Product", back_populates="category", lazy="dynamic")

    def to_dict(self, include_counts: bool = False) -> dict:
        data = {
            "category_id": self.category_id,
            "category_name": self.category_name,
            "description": self.description,
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if include_counts:
            data["active_product_count"] = self.products.filter_by(is_active=True).count()
            data["total_product_count"] = self.products.count()
        return data
