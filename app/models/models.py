"""
models.py — SQLAlchemy ORM definitions that mirror the schema from the assignment.

Lookup tables (StoreBrand, StoreType, City, State, Country, Region) are
populated via get-or-create during ingestion — they are NEVER pre-seeded.
"""

from datetime import datetime
from sqlalchemy import (
    Column, Integer, String, Float, Boolean,
    DateTime, Date, ForeignKey, UniqueConstraint, CheckConstraint,
)
from sqlalchemy.orm import relationship
from app.core.database import Base


# ---------------------------------------------------------------------------
# Shared timestamp mixin
# ---------------------------------------------------------------------------
class TimestampMixin:
    created_on = Column(DateTime, default=datetime.utcnow, nullable=False)
    modified_on = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


# ---------------------------------------------------------------------------
# Lookup tables — all share the same minimal structure
# ---------------------------------------------------------------------------
class StoreBrand(TimestampMixin, Base):
    __tablename__ = "store_brands"
    id   = Column(Integer, primary_key=True)
    name = Column(String(255), unique=True, nullable=False)


class StoreType(TimestampMixin, Base):
    __tablename__ = "store_types"
    id   = Column(Integer, primary_key=True)
    name = Column(String(255), unique=True, nullable=False)


class City(TimestampMixin, Base):
    __tablename__ = "cities"
    id   = Column(Integer, primary_key=True)
    name = Column(String(255), unique=True, nullable=False)


class State(TimestampMixin, Base):
    __tablename__ = "states"
    id   = Column(Integer, primary_key=True)
    name = Column(String(255), unique=True, nullable=False)


class Country(TimestampMixin, Base):
    __tablename__ = "countries"
    id   = Column(Integer, primary_key=True)
    name = Column(String(255), unique=True, nullable=False)


class Region(TimestampMixin, Base):
    __tablename__ = "regions"
    id   = Column(Integer, primary_key=True)
    name = Column(String(255), unique=True, nullable=False)


# ---------------------------------------------------------------------------
# Stores
# ---------------------------------------------------------------------------
class Store(TimestampMixin, Base):
    __tablename__ = "stores"

    id               = Column(Integer, primary_key=True)
    store_id         = Column(String(255), unique=True, nullable=False)
    store_external_id = Column(String(255), default="")
    name             = Column(String(255), nullable=False)
    title            = Column(String(255), nullable=False)
    store_brand_id   = Column(Integer, ForeignKey("store_brands.id", ondelete="SET NULL"), nullable=True)
    store_type_id    = Column(Integer, ForeignKey("store_types.id",  ondelete="SET NULL"), nullable=True)
    city_id          = Column(Integer, ForeignKey("cities.id",       ondelete="SET NULL"), nullable=True)
    state_id         = Column(Integer, ForeignKey("states.id",       ondelete="SET NULL"), nullable=True)
    country_id       = Column(Integer, ForeignKey("countries.id",    ondelete="SET NULL"), nullable=True)
    region_id        = Column(Integer, ForeignKey("regions.id",      ondelete="SET NULL"), nullable=True)
    latitude         = Column(Float, default=0.0)
    longitude        = Column(Float, default=0.0)
    is_active        = Column(Boolean, default=True)

    # relationships (optional — useful for future reads)
    brand   = relationship("StoreBrand", lazy="select")
    type    = relationship("StoreType",  lazy="select")
    city    = relationship("City",       lazy="select")
    state   = relationship("State",      lazy="select")
    country = relationship("Country",    lazy="select")
    region  = relationship("Region",     lazy="select")


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------
class User(TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("user_type IN (1, 2, 3, 7)", name="ck_users_user_type"),
    )

    id                  = Column(Integer, primary_key=True)
    username            = Column(String(150), unique=True, nullable=False)
    first_name          = Column(String(150), default="")
    last_name           = Column(String(150), default="")
    email               = Column(String(254), nullable=False)
    user_type           = Column(Integer, nullable=False)
    phone_number        = Column(String(32), default="")
    supervisor_id       = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    is_active           = Column(Boolean, default=True)

    # self-referential relationship
    supervisor  = relationship("User", remote_side="User.id", lazy="select")
    subordinates = relationship("User", back_populates="supervisor", lazy="select")


# ---------------------------------------------------------------------------
# Store-User Mapping (PermanentJourneyPlan)
# ---------------------------------------------------------------------------
class PermanentJourneyPlan(TimestampMixin, Base):
    __tablename__ = "permanent_journey_plans"
    __table_args__ = (
        UniqueConstraint("user_id", "store_id", "date", name="uq_pjp_user_store_date"),
    )

    id        = Column(Integer, primary_key=True)
    user_id   = Column(Integer, ForeignKey("users.id",  ondelete="CASCADE"), nullable=False)
    store_id  = Column(Integer, ForeignKey("stores.id", ondelete="CASCADE"), nullable=False)
    date      = Column(Date, nullable=False)
    is_active = Column(Boolean, default=True)

    user  = relationship("User",  lazy="select")
    store = relationship("Store", lazy="select")
