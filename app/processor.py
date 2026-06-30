"""
processor.py
------------
InvoiceProcessor: the orchestration layer that ties together extraction,
validation, duplicate detection, AI-based category prediction, and database
persistence for a single invoice file or a batch of files.
"""

import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

from app.config import settings
from app.database import db_manager
from app.extractor import InvoiceExtractor
from app.validator import InvoiceValidator
from app.classifier import ExpenseClassifier
from app.models import ValidationStatus, PaymentStatus
from app.logger import processing_logger, activity_logger


@dataclass
class ProcessingResult:
    file_name: str
    success: bool
    invoice_id: Optional[int] = None
    validation_status: Optional[str] = None
    errors: Optional[list] = None
    is_duplicate: bool = False
    message: str = ""


class InvoiceProcessor:
    def __init__(self):
        self.extractor = InvoiceExtractor()
        self.validator = InvoiceValidator()
        self.classifier = ExpenseClassifier()

    def _validate_file(self, path: Path) -> Optional[str]:
        if not path.exists():
            return "File does not exist"
        if path.suffix.lower() not in settings.ALLOWED_EXTENSIONS:
            return f"Unsupported file format: {path.suffix}"
        size_mb = path.stat().st_size / (1024 * 1024)
        if size_mb > settings.MAX_FILE_SIZE_MB:
            return f"File too large: {size_mb:.1f}MB (limit {settings.MAX_FILE_SIZE_MB}MB)"
        return None

    def process_file(self, file_path: str, store_copy: bool = True) -> ProcessingResult:
        path = Path(file_path)
        file_error = self._validate_file(path)
        if file_error:
            processing_logger.error(f"Rejected file {path}: {file_error}")
            with db_manager.session_scope() as session:
                db_manager.log_activity(session, "UPLOAD_REJECTED", f"{path.name}: {file_error}", success=False)
            return ProcessingResult(file_name=path.name, success=False, message=file_error)

        try:
            extracted = self.extractor.extract(str(path))
        except Exception as e:
            processing_logger.error(f"Corrupted/unreadable PDF {path.name}: {e}")
            with db_manager.session_scope() as session:
                db_manager.log_activity(session, "PROCESSING_FAILED", f"{path.name}: {e}", success=False)
            return ProcessingResult(file_name=path.name, success=False, message=f"Corrupted PDF or read error: {e}")

        with db_manager.session_scope() as session:
            duplicate = db_manager.find_duplicate(
                session, extracted.invoice_number or "", extracted.vendor_name or "", extracted.file_hash
            )
            is_duplicate = duplicate is not None

            validation = self.validator.validate(extracted, is_duplicate=is_duplicate)
            category = self.classifier.predict(extracted.vendor_name, extracted.raw_text)

            stored_path = str(path)
            if store_copy:
                dest = settings.INVOICE_UPLOAD_DIR / path.name
                try:
                    if path.resolve() != dest.resolve():
                        shutil.copy2(path, dest)
                    stored_path = str(dest)
                except Exception as e:
                    processing_logger.warning(f"Could not copy {path.name} into archive: {e}")

            invoice_data = {
                "invoice_number": extracted.invoice_number or f"UNKNOWN-{extracted.file_hash[:8]}",
                "vendor_name": extracted.vendor_name or "Unknown Vendor",
                "customer_name": extracted.customer_name,
                "invoice_date": extracted.invoice_date,
                "due_date": extracted.due_date,
                "tax_amount": extracted.tax_amount,
                "total_amount": extracted.total_amount,
                "currency": extracted.currency,
                "payment_status": PaymentStatus.PENDING,
                "validation_status": validation.status,
                "validation_errors": validation.as_json(),
                "expense_category": category,
                "source_file": stored_path,
                "file_hash": extracted.file_hash,
                "is_duplicate": is_duplicate,
            }

            # normalize date strings to actual date objects for the DB layer
            from datetime import datetime as _dt
            for key in ("invoice_date", "due_date"):
                val = invoice_data[key]
                if val:
                    try:
                        invoice_data[key] = _dt.strptime(val, "%Y-%m-%d").date()
                    except ValueError:
                        invoice_data[key] = None

            invoice = db_manager.create_invoice(session, invoice_data)
            db_manager.log_activity(
                session, "INVOICE_PROCESSED",
                f"{path.name} -> invoice_id={invoice.id} status={validation.status.value} duplicate={is_duplicate}",
                success=True,
            )

            processing_logger.info(
                f"Processed {path.name}: id={invoice.id} status={validation.status.value} "
                f"duplicate={is_duplicate} category={category}"
            )

            return ProcessingResult(
                file_name=path.name,
                success=True,
                invoice_id=invoice.id,
                validation_status=validation.status.value,
                errors=validation.errors,
                is_duplicate=is_duplicate,
                message="Processed successfully",
            )

    def process_batch(self, file_paths: List[str]) -> List[ProcessingResult]:
        results = []
        for fp in file_paths:
            try:
                results.append(self.process_file(fp))
            except Exception as e:
                processing_logger.exception(f"Unexpected failure processing {fp}")
                results.append(ProcessingResult(file_name=Path(fp).name, success=False, message=str(e)))
        return results

    def process_directory(self, directory: str) -> List[ProcessingResult]:
        dir_path = Path(directory)
        pdf_files = sorted(dir_path.glob("*.pdf"))
        activity_logger.info(f"Batch processing {len(pdf_files)} files from {directory}")
        return self.process_batch([str(p) for p in pdf_files])
