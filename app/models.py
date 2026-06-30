"""
models.py
---------
SQLAlchemy ORM models defining the database schema.

Tables:
    vendors   -> normalized vendor master data
    invoices  -> core invoice records (FK to vendors)
    activity_logs -> persisted audit trail (mirrors file logs, queryable)
"""

import enum
from datetime import datetime

from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    Date,
    DateTime,
    ForeignKey,
    Enum,
    Boolean,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


class PaymentStatus(str, enum.Enum):
    PENDING = "Pending"
    PAID = "Paid"
    OVERDUE = "Overdue"
    PARTIAL = "Partial"


class ValidationStatus(str, enum.Enum):
    VALID = "Valid"
    INVALID = "Invalid"
    NEEDS_REVIEW = "Needs Review"


class Vendor(Base):
    __tablename__ = "vendors"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False, unique=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    invoices = relationship("Invoice", back_populates="vendor")

    def __repr__(self):
        return f"<Vendor id={self.id} name={self.name!r}>"


class Invoice(Base):
    __tablename__ = "invoices"
    # Note: no DB-level unique constraint on (invoice_number, vendor_id) --
    # duplicates are intentionally allowed to be *stored* (so they show up in
    # records/audit trail) but are flagged via is_duplicate / validation_status
    # by the application's duplicate-detection logic in database.find_duplicate().

    id = Column(Integer, primary_key=True, autoincrement=True)

    invoice_number = Column(String(100), nullable=False, index=True)
    vendor_id = Column(Integer, ForeignKey("vendors.id"), nullable=False)
    customer_name = Column(String(255), nullable=True)

    invoice_date = Column(Date, nullable=True)
    due_date = Column(Date, nullable=True)

    tax_amount = Column(Float, default=0.0)
    total_amount = Column(Float, default=0.0)
    currency = Column(String(10), default="USD")

    payment_status = Column(
        Enum(PaymentStatus), default=PaymentStatus.PENDING, nullable=False
    )
    validation_status = Column(
        Enum(ValidationStatus), default=ValidationStatus.NEEDS_REVIEW
    )
    validation_errors = Column(Text, nullable=True)  # JSON-encoded list of issues

    expense_category = Column(String(100), nullable=True)  # bonus: AI classification

    source_file = Column(String(500), nullable=True)
    file_hash = Column(String(64), nullable=True, index=True)  # for duplicate detect

    is_duplicate = Column(Boolean, default=False)

    processing_date = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    vendor = relationship("Vendor", back_populates="invoices")

    def __repr__(self):
        return (
            f"<Invoice id={self.id} number={self.invoice_number!r} "
            f"total={self.total_amount} status={self.payment_status}>"
        )

    def to_dict(self):
        return {
            "id": self.id,
            "invoice_number": self.invoice_number,
            "vendor": self.vendor.name if self.vendor else None,
            "customer_name": self.customer_name,
            "invoice_date": self.invoice_date.isoformat() if self.invoice_date else None,
            "due_date": self.due_date.isoformat() if self.due_date else None,
            "tax_amount": self.tax_amount,
            "total_amount": self.total_amount,
            "currency": self.currency,
            "payment_status": self.payment_status.value if self.payment_status else None,
            "validation_status": self.validation_status.value if self.validation_status else None,
            "validation_errors": self.validation_errors,
            "expense_category": self.expense_category,
            "source_file": self.source_file,
            "is_duplicate": self.is_duplicate,
            "processing_date": self.processing_date.isoformat() if self.processing_date else None,
        }


class ActivityLog(Base):
    __tablename__ = "activity_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    action = Column(String(100), nullable=False)  # UPLOAD, VALIDATE, EXPORT, ERROR...
    detail = Column(Text, nullable=True)
    success = Column(Boolean, default=True)
    timestamp = Column(DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<ActivityLog {self.action} success={self.success}>"
