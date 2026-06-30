"""
test_core.py
------------
Basic unit tests covering the validation engine, expense classifier, and
end-to-end processing of the bundled sample invoices.

Run with: pytest tests/ -v
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

from app.extractor import ExtractedInvoice
from app.validator import InvoiceValidator
from app.classifier import ExpenseClassifier
from app.models import ValidationStatus


def test_valid_invoice_passes():
    data = ExtractedInvoice(
        invoice_number="INV-2001",
        vendor_name="Test Vendor",
        invoice_date="2026-06-01",
        due_date="2026-06-15",
        tax_amount=10.0,
        total_amount=110.0,
    )
    result = InvoiceValidator().validate(data)
    assert result.status == ValidationStatus.VALID
    assert result.errors == []


def test_missing_invoice_number_flagged():
    data = ExtractedInvoice(
        invoice_number=None,
        vendor_name="Test Vendor",
        invoice_date="2026-06-01",
        total_amount=100.0,
    )
    result = InvoiceValidator().validate(data)
    assert result.status == ValidationStatus.INVALID
    assert any("invoice_number" in e for e in result.errors)


def test_due_date_before_invoice_date_flagged():
    data = ExtractedInvoice(
        invoice_number="INV-2002",
        vendor_name="Test Vendor",
        invoice_date="2026-06-10",
        due_date="2026-06-01",
        total_amount=100.0,
    )
    result = InvoiceValidator().validate(data)
    assert any("earlier than invoice_date" in e for e in result.errors)


def test_tax_exceeding_total_flagged():
    data = ExtractedInvoice(
        invoice_number="INV-2003",
        vendor_name="Test Vendor",
        invoice_date="2026-06-10",
        tax_amount=500.0,
        total_amount=100.0,
    )
    result = InvoiceValidator().validate(data)
    assert any("exceeds total_amount" in e for e in result.errors)


def test_duplicate_flagged_invalid():
    data = ExtractedInvoice(
        invoice_number="INV-2004",
        vendor_name="Test Vendor",
        invoice_date="2026-06-10",
        total_amount=100.0,
    )
    result = InvoiceValidator().validate(data, is_duplicate=True)
    assert result.status == ValidationStatus.INVALID
    assert any("Duplicate" in e for e in result.errors)


def test_classifier_detects_software_category():
    category = ExpenseClassifier().predict("Acme Cloud Hosting Co", "AWS Server Hosting API")
    assert category == "Software & Subscriptions"


def test_classifier_default_category():
    category = ExpenseClassifier().predict("", "")
    assert category == "General / Uncategorized"


def test_classifier_detects_travel_category():
    category = ExpenseClassifier().predict("SkyLine Travel & Logistics", "Flight booking hotel taxi")
    assert category == "Travel & Logistics"
