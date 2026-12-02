"""User model for authentication and role-based access control."""

from app.extensions import bcrypt, db
from app.models import utc_now


class User(db.Model):
    __tablename__ = "users"

    ROLE_ADMIN = "admin"
    ROLE_STAFF = "staff"
    VALID_ROLES = (ROLE_ADMIN, ROLE_STAFF)

    user_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(
        db.Enum(ROLE_ADMIN, ROLE_STAFF, name="user_role_enum"),
        nullable=False,
        default=ROLE_STAFF,
    )
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)

    orders = db.relationship("Order", back_populates="creator", lazy="dynamic")
    stock_movements = db.relationship("StockMovement", back_populates="creator", lazy="dynamic")

    def set_password(self, raw_password: str) -> None:
        """Hash and store a plaintext password using bcrypt."""
        self.password_hash = bcrypt.generate_password_hash(raw_password).decode("utf-8")

    def check_password(self, raw_password: str) -> bool:
        """Verify a plaintext password against the stored bcrypt hash."""
        return bcrypt.check_password_hash(self.password_hash, raw_password)

    def to_dict(self) -> dict:
        return {
            "user_id": self.user_id,
            "username": self.username,
            "email": self.email,
            "role": self.role,
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
