"""
database.py
-----------
DatabaseManager: a single point of access to persistence.
Wraps SQLAlchemy session handling and exposes clean CRUD + search/filter
methods so the rest of the app never touches raw SQL or sessions directly.
"""

from contextlib import contextmanager
from datetime import date, datetime
from typing import Optional, List

from sqlalchemy import create_engine, func, and_
from sqlalchemy.orm import sessionmaker, joinedload

from app.config import settings
from app.models import Base, Vendor, Invoice, ActivityLog, PaymentStatus, ValidationStatus
from app.logger import activity_logger


class DatabaseManager:
    def __init__(self, db_url: str = None):
        self.engine = create_engine(db_url or settings.DATABASE_URL, future=True)
        self.Session = sessionmaker(bind=self.engine, future=True, expire_on_commit=False)
        Base.metadata.create_all(self.engine)

    @contextmanager
    def session_scope(self):
        session = self.Session()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    # ---------------- Vendor helpers ----------------

    def get_or_create_vendor(self, session, name: str) -> Vendor:
        name = (name or "Unknown Vendor").strip()
        vendor = session.query(Vendor).filter(func.lower(Vendor.name) == name.lower()).first()
        if not vendor:
            vendor = Vendor(name=name)
            session.add(vendor)
            session.flush()
        return vendor

    # ---------------- Invoice CRUD ----------------

    def find_duplicate(self, session, invoice_number: str, vendor_name: str, file_hash: str):
        """Detect duplicates either by (invoice_number + vendor) or identical file hash."""
        q = session.query(Invoice).join(Vendor)
        by_number = q.filter(
            and_(
                Invoice.invoice_number == invoice_number,
                func.lower(Vendor.name) == (vendor_name or "").lower(),
            )
        ).first()
        if by_number:
            return by_number
        if file_hash:
            by_hash = session.query(Invoice).filter(Invoice.file_hash == file_hash).first()
            if by_hash:
                return by_hash
        return None

    def create_invoice(self, session, data: dict) -> Invoice:
        vendor = self.get_or_create_vendor(session, data.get("vendor_name"))
        invoice = Invoice(
            invoice_number=data["invoice_number"],
            vendor_id=vendor.id,
            customer_name=data.get("customer_name"),
            invoice_date=data.get("invoice_date"),
            due_date=data.get("due_date"),
            tax_amount=data.get("tax_amount") or 0.0,
            total_amount=data.get("total_amount") or 0.0,
            currency=data.get("currency") or "USD",
            payment_status=data.get("payment_status") or PaymentStatus.PENDING,
            validation_status=data.get("validation_status") or ValidationStatus.NEEDS_REVIEW,
            validation_errors=data.get("validation_errors"),
            expense_category=data.get("expense_category"),
            source_file=data.get("source_file"),
            file_hash=data.get("file_hash"),
            is_duplicate=data.get("is_duplicate", False),
        )
        session.add(invoice)
        session.flush()
        return invoice

    def update_invoice(self, session, invoice_id: int, **fields) -> Optional[Invoice]:
        invoice = session.get(Invoice, invoice_id)
        if not invoice:
            return None
        for key, value in fields.items():
            if hasattr(invoice, key):
                setattr(invoice, key, value)
        invoice.updated_at = datetime.utcnow()
        session.flush()
        return invoice

    def delete_invoice(self, session, invoice_id: int) -> bool:
        invoice = session.get(Invoice, invoice_id)
        if not invoice:
            return False
        session.delete(invoice)
        return True

    def get_invoice(self, session, invoice_id: int) -> Optional[Invoice]:
        return session.query(Invoice).options(joinedload(Invoice.vendor)).get(invoice_id)

    # ---------------- Search & Filtering ----------------

    def search_invoices(
        self,
        session,
        invoice_number: str = None,
        vendor_name: str = None,
        date_from: date = None,
        date_to: date = None,
        payment_status: str = None,
        min_amount: float = None,
        max_amount: float = None,
    ) -> List[Invoice]:
        q = session.query(Invoice).options(joinedload(Invoice.vendor)).join(Vendor)

        if invoice_number:
            q = q.filter(Invoice.invoice_number.ilike(f"%{invoice_number}%"))
        if vendor_name:
            q = q.filter(Vendor.name.ilike(f"%{vendor_name}%"))
        if date_from:
            q = q.filter(Invoice.invoice_date >= date_from)
        if date_to:
            q = q.filter(Invoice.invoice_date <= date_to)
        if payment_status:
            q = q.filter(Invoice.payment_status == payment_status)
        if min_amount is not None:
            q = q.filter(Invoice.total_amount >= min_amount)
        if max_amount is not None:
            q = q.filter(Invoice.total_amount <= max_amount)

        return q.order_by(Invoice.processing_date.desc()).all()

    def all_invoices(self, session) -> List[Invoice]:
        return (
            session.query(Invoice)
            .options(joinedload(Invoice.vendor))
            .order_by(Invoice.processing_date.desc())
            .all()
        )

    # ---------------- Dashboard aggregates ----------------

    def dashboard_stats(self, session) -> dict:
        total_invoices = session.query(func.count(Invoice.id)).scalar() or 0
        total_vendors = session.query(func.count(Vendor.id)).scalar() or 0
        total_amount = session.query(func.coalesce(func.sum(Invoice.total_amount), 0.0)).scalar()
        pending_amount = (
            session.query(func.coalesce(func.sum(Invoice.total_amount), 0.0))
            .filter(Invoice.payment_status.in_([PaymentStatus.PENDING, PaymentStatus.OVERDUE]))
            .scalar()
        )
        validation_errors = (
            session.query(func.count(Invoice.id))
            .filter(Invoice.validation_status == ValidationStatus.INVALID)
            .scalar()
        )
        recent = (
            session.query(Invoice)
            .options(joinedload(Invoice.vendor))
            .order_by(Invoice.processing_date.desc())
            .limit(10)
            .all()
        )
        return {
            "total_invoices": total_invoices,
            "total_vendors": total_vendors,
            "total_amount": total_amount,
            "pending_amount": pending_amount,
            "validation_errors": validation_errors,
            "recent": recent,
        }

    # ---------------- Activity log persistence ----------------

    def log_activity(self, session, action: str, detail: str = "", success: bool = True):
        entry = ActivityLog(action=action, detail=detail, success=success)
        session.add(entry)
        activity_logger.info(f"{action} | success={success} | {detail}")


db_manager = DatabaseManager()
