"""
extractor.py
------------
InvoiceExtractor: pulls structured fields out of an invoice PDF using
text extraction (pdfplumber) with a regex-pattern field-matching engine.
Falls back to OCR (pytesseract + pdf2image) for scanned/image-only PDFs
if those optional dependencies are installed (bonus feature).
"""

import hashlib
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional

import pdfplumber

from app.logger import processing_logger


@dataclass
class ExtractedInvoice:
    invoice_number: Optional[str] = None
    vendor_name: Optional[str] = None
    customer_name: Optional[str] = None
    invoice_date: Optional[str] = None
    due_date: Optional[str] = None
    tax_amount: Optional[float] = None
    total_amount: Optional[float] = None
    currency: Optional[str] = "USD"
    raw_text: str = ""
    source_file: str = ""
    file_hash: str = ""
    extraction_warnings: list = field(default_factory=list)


class InvoiceExtractor:
    """Extracts invoice fields from PDF text using labeled regex patterns."""

    PATTERNS = {
        "invoice_number": r"(?:invoice\s*(?:no\.?|number|#)\s*[:\-]?\s*)([A-Za-z0-9\-\/]+)",
        "invoice_date": r"(?:invoice\s*date\s*[:\-]?\s*)([0-9]{1,4}[\/\-][0-9]{1,2}[\/\-][0-9]{1,4})",
        "due_date": r"(?:due\s*date\s*[:\-]?\s*)([0-9]{1,4}[\/\-][0-9]{1,2}[\/\-][0-9]{1,4})",
        "tax_amount": r"(?:tax|vat|gst)\s*(?:amount)?\s*[:\-]?\s*\$?\s*([0-9,]+\.?[0-9]*)",
        "total_amount": r"(?:total\s*(?:amount|due)?)\s*[:\-]?\s*\$?\s*([0-9,]+\.?[0-9]*)",
        "vendor_name": r"(?:vendor|from|seller|company)\s*[:\-]?\s*([A-Za-z0-9 &.,\-]+)",
        "customer_name": r"(?:customer|bill\s*to|client)\s*[:\-]?\s*([A-Za-z0-9 &.,\-]+)",
        "currency": r"\b(USD|EUR|GBP|PKR|AED|INR)\b",
    }

    DATE_FORMATS = ["%Y-%m-%d", "%d-%m-%Y", "%m/%d/%Y", "%d/%m/%Y", "%Y/%m/%d"]

    def _hash_file(self, path: Path) -> str:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                h.update(chunk)
        return h.hexdigest()

    def _extract_text(self, path: Path) -> str:
        text_parts = []
        try:
            with pdfplumber.open(path) as pdf:
                for page in pdf.pages:
                    page_text = page.extract_text() or ""
                    text_parts.append(page_text)
        except Exception as e:
            processing_logger.error(f"Failed reading PDF {path}: {e}")
            raise
        full_text = "\n".join(text_parts)

        # OCR fallback for scanned/image-only PDFs
        if not full_text.strip():
            full_text = self._ocr_fallback(path)
        return full_text

    def _ocr_fallback(self, path: Path) -> str:
        """Bonus: OCR support for scanned invoices, if optional libs are present."""
        try:
            import pytesseract
            from pdf2image import convert_from_path

            processing_logger.info(f"Falling back to OCR for {path.name}")
            images = convert_from_path(str(path))
            return "\n".join(pytesseract.image_to_string(img) for img in images)
        except ImportError:
            processing_logger.warning(
                "OCR libraries (pytesseract/pdf2image) not installed; "
                "skipping OCR fallback."
            )
            return ""
        except Exception as e:
            processing_logger.warning(f"OCR fallback failed for {path.name}: {e}")
            return ""

    def _parse_date(self, raw: str) -> Optional[str]:
        if not raw:
            return None
        raw = raw.strip()
        for fmt in self.DATE_FORMATS:
            try:
                return datetime.strptime(raw, fmt).date().isoformat()
            except ValueError:
                continue
        return None  # unparseable -> flagged later by validator

    def _parse_amount(self, raw: str) -> Optional[float]:
        if not raw:
            return None
        cleaned = raw.replace(",", "").strip()
        try:
            return round(float(cleaned), 2)
        except ValueError:
            return None

    def extract(self, file_path: str) -> ExtractedInvoice:
        path = Path(file_path)
        result = ExtractedInvoice(source_file=str(path.name))
        result.file_hash = self._hash_file(path)

        text = self._extract_text(path)
        result.raw_text = text

        if not text.strip():
            result.extraction_warnings.append("No extractable text found in PDF (even after OCR).")
            return result

        lower_text = text  # regex is case-insensitive below

        for field_name, pattern in self.PATTERNS.items():
            match = re.search(pattern, lower_text, flags=re.IGNORECASE)
            if not match:
                result.extraction_warnings.append(f"Could not detect field: {field_name}")
                continue
            value = match.group(1).strip()

            if field_name in ("invoice_date", "due_date"):
                parsed = self._parse_date(value)
                setattr(result, field_name, parsed or value)
                if not parsed:
                    result.extraction_warnings.append(f"Unparseable date format for {field_name}: {value}")
            elif field_name in ("tax_amount", "total_amount"):
                parsed_amt = self._parse_amount(value)
                setattr(result, field_name, parsed_amt)
                if parsed_amt is None:
                    result.extraction_warnings.append(f"Unparseable numeric value for {field_name}: {value}")
            elif field_name in ("vendor_name", "customer_name"):
                # trim trailing newline-captured noise
                value = value.split("\n")[0].strip(" .,-")
                setattr(result, field_name, value)
            else:
                setattr(result, field_name, value.upper() if field_name == "currency" else value)

        return result
