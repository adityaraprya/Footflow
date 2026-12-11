from datetime import datetime
from enum import Enum
from uuid import uuid4
from sqlalchemy import Boolean, DateTime, Enum as SAEnum, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

class Base(DeclarativeBase):
    pass

class UserRole(str, Enum):
    admin = "admin"
    buyer = "buyer"
    factory_staff = "factory_staff"

class OrderStatus(str, Enum):
    submitted = "submitted"
    under_review = "under_review"
    approved = "approved"
    rejected = "rejected"
    in_production = "in_production"
    partially_dispatched = "partially_dispatched"
    completed = "completed"
    cancelled = "cancelled"

class PairStatus(str, Enum):
    not_started = "not_started"
    in_production = "in_production"
    quality_hold = "quality_hold"
    passed = "passed"
    packed = "packed"
    dispatched = "dispatched"

class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(SAEnum(UserRole, name="user_role"), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    buyer_profile: Mapped["Buyer | None"] = relationship(back_populates="user", uselist=False)

class Buyer(Base):
    __tablename__ = "buyers"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), unique=True, index=True)
    business_name: Mapped[str] = mapped_column(String(200), nullable=False)
    contact_name: Mapped[str] = mapped_column(String(160), nullable=False)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True, nullable=False)
    phone: Mapped[str] = mapped_column(String(30), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    user: Mapped["User | None"] = relationship(back_populates="buyer_profile")
    orders: Mapped[list["Order"]] = relationship(back_populates="buyer")

class Product(Base):
    __tablename__ = "products"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    sku: Mapped[str] = mapped_column(String(80), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    is_custom: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

class Order(Base):
    __tablename__ = "orders"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    order_number: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    buyer_id: Mapped[str] = mapped_column(ForeignKey("buyers.id"), nullable=False, index=True)
    status: Mapped[OrderStatus] = mapped_column(SAEnum(OrderStatus, name="order_status"), default=OrderStatus.submitted)
    requested_delivery_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    committed_delivery_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    buyer: Mapped[Buyer] = relationship(back_populates="orders")
    items: Mapped[list["OrderItem"]] = relationship(back_populates="order", cascade="all, delete-orphan")

class OrderItem(Base):
    __tablename__ = "order_items"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    order_id: Mapped[str] = mapped_column(ForeignKey("orders.id"), nullable=False, index=True)
    product_id: Mapped[str | None] = mapped_column(ForeignKey("products.id"))
    description: Mapped[str] = mapped_column(String(250), nullable=False)
    colour: Mapped[str | None] = mapped_column(String(80))
    leather_specification: Mapped[str | None] = mapped_column(String(160))
    sole_specification: Mapped[str | None] = mapped_column(String(160))
    quantity_pairs: Mapped[int] = mapped_column(Integer, nullable=False)
    size_breakdown_json: Mapped[str | None] = mapped_column(Text)
    customization_notes: Mapped[str | None] = mapped_column(Text)
    order: Mapped[Order] = relationship(back_populates="items")
    pairs: Mapped[list["PairUnit"]] = relationship(back_populates="order_item", cascade="all, delete-orphan")

class PairUnit(Base):
    __tablename__ = "pair_units"
    __table_args__ = (UniqueConstraint("pair_code", name="uq_pair_code"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    order_item_id: Mapped[str] = mapped_column(ForeignKey("order_items.id"), nullable=False, index=True)
    pair_code: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    size: Mapped[str] = mapped_column(String(12), nullable=False)
    status: Mapped[PairStatus] = mapped_column(SAEnum(PairStatus, name="pair_status"), default=PairStatus.not_started)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    order_item: Mapped[OrderItem] = relationship(back_populates="pairs")
    events: Mapped[list["ProductionEvent"]] = relationship(back_populates="pair", cascade="all, delete-orphan")

class ProductionEvent(Base):
    __tablename__ = "production_events"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    pair_id: Mapped[str] = mapped_column(ForeignKey("pair_units.id"), nullable=False, index=True)
    stage: Mapped[str] = mapped_column(String(80), nullable=False)
    event_type: Mapped[str] = mapped_column(String(40), nullable=False, default="stage_update")
    result: Mapped[str | None] = mapped_column(String(80))
    notes: Mapped[str | None] = mapped_column(Text)
    recorded_by: Mapped[str | None] = mapped_column(String(36))
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    batch_id: Mapped[str | None] = mapped_column(ForeignKey("production_batches.id", ondelete="SET NULL"), index=True)
    pair: Mapped[PairUnit] = relationship(back_populates="events")
    batch: Mapped["ProductionBatch | None"] = relationship(back_populates="events")


class ProductionBatch(Base):
    __tablename__ = "production_batches"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    batch_code: Mapped[str] = mapped_column(String(80), unique=True, index=True, nullable=False)
    stage: Mapped[str] = mapped_column(String(80), nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="completed")
    notes: Mapped[str | None] = mapped_column(Text)
    recorded_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    pair_links: Mapped[list["ProductionBatchPair"]] = relationship(back_populates="batch", cascade="all, delete-orphan")
    events: Mapped[list["ProductionEvent"]] = relationship(back_populates="batch")

class ProductionBatchPair(Base):
    __tablename__ = "production_batch_pairs"
    __table_args__ = (UniqueConstraint("batch_id", "pair_id", name="uq_batch_pair"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    batch_id: Mapped[str] = mapped_column(ForeignKey("production_batches.id", ondelete="CASCADE"), nullable=False, index=True)
    pair_id: Mapped[str] = mapped_column(ForeignKey("pair_units.id", ondelete="CASCADE"), nullable=False, index=True)
    batch: Mapped[ProductionBatch] = relationship(back_populates="pair_links")
