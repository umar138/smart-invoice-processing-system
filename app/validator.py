"""
validator.py
------------
InvoiceValidator: rule-based validation engine applied to extracted
invoice data before it is persisted to the database.
"""

import json
import re
from datetime import date, datetime
from dataclasses import dataclass
from typing import List

from app.extractor import ExtractedInvoice
from app.models import ValidationStatus
from app.logger import validation_logger

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
INVOICE_NUMBER_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9\-\/]{1,49}$")


@dataclass
class ValidationResult:
    status: ValidationStatus
    errors: List[str]

    def as_json(self) -> str:
        return json.dumps(self.errors)


class InvoiceValidator:
    def validate(self, data: ExtractedInvoice, is_duplicate: bool = False) -> ValidationResult:
        errors: List[str] = list(data.extraction_warnings)  # carry forward extraction issues

        # Required fields
        if not data.invoice_number:
            errors.append("Missing field: invoice_number")
        elif not INVOICE_NUMBER_RE.match(data.invoice_number):
            errors.append(f"Invalid invoice number format: {data.invoice_number!r}")

        if not data.vendor_name:
            errors.append("Missing field: vendor_name")

        if not data.invoice_date:
            errors.append("Missing field: invoice_date")
        elif not DATE_RE.match(data.invoice_date):
            errors.append(f"Invalid invoice_date format: {data.invoice_date!r}")

        if data.due_date and not DATE_RE.match(data.due_date):
            errors.append(f"Invalid due_date format: {data.due_date!r}")

        if data.invoice_date and data.due_date and DATE_RE.match(data.invoice_date) and DATE_RE.match(data.due_date):
            inv_d = datetime.strptime(data.invoice_date, "%Y-%m-%d").date()
            due_d = datetime.strptime(data.due_date, "%Y-%m-%d").date()
            if due_d < inv_d:
                errors.append("due_date is earlier than invoice_date")

        if data.total_amount is None:
            errors.append("Missing or invalid field: total_amount")
        elif data.total_amount < 0:
            errors.append("total_amount cannot be negative")

        if data.tax_amount is not None and data.tax_amount < 0:
            errors.append("tax_amount cannot be negative")

        if (
            data.total_amount is not None
            and data.tax_amount is not None
            and data.tax_amount > data.total_amount
        ):
            errors.append("tax_amount exceeds total_amount")

        if is_duplicate:
            errors.append("Duplicate invoice number detected for this vendor")

        if errors:
            status = ValidationStatus.INVALID if any(
                "Missing" in e or "Duplicate" in e for e in errors
            ) else ValidationStatus.NEEDS_REVIEW
        else:
            status = ValidationStatus.VALID

        if errors:
            validation_logger.warning(
                f"{data.source_file} | status={status.value} | issues={errors}"
            )

        return ValidationResult(status=status, errors=errors)
