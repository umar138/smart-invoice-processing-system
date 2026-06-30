"""
classifier.py
-------------
ExpenseClassifier: lightweight keyword/heuristic-based classification engine
that predicts an expense category for an invoice from vendor name and raw
text content. This acts as the "AI-Based Invoice Classification" /
"Expense Category Prediction" bonus feature without requiring an external
ML model or network call -- making it fast, deterministic, and dependency-free.
"""

from typing import Optional

CATEGORY_KEYWORDS = {
    "Software & Subscriptions": [
        "software", "saas", "license", "subscription", "cloud", "hosting",
        "aws", "azure", "github", "api", "server",
    ],
    "Office Supplies": [
        "stationery", "paper", "printer", "ink", "office supplies", "furniture",
    ],
    "Utilities": [
        "electricity", "water bill", "gas bill", "utility", "internet", "telecom",
    ],
    "Travel & Logistics": [
        "flight", "airline", "hotel", "taxi", "uber", "travel", "logistics",
        "shipping", "freight", "courier",
    ],
    "Professional Services": [
        "consulting", "legal", "accounting", "audit", "advisory", "agency",
    ],
    "Marketing & Advertising": [
        "marketing", "advertising", "campaign", "media", "promo",
    ],
    "Raw Materials & Inventory": [
        "raw material", "inventory", "supplier", "manufacturing", "parts",
    ],
    "Maintenance & Repairs": [
        "maintenance", "repair", "service charge", "equipment",
    ],
}

DEFAULT_CATEGORY = "General / Uncategorized"


class ExpenseClassifier:
    def predict(self, vendor_name: Optional[str], raw_text: Optional[str]) -> str:
        haystack = f"{vendor_name or ''} {raw_text or ''}".lower()
        if not haystack.strip():
            return DEFAULT_CATEGORY

        scores = {}
        for category, keywords in CATEGORY_KEYWORDS.items():
            score = sum(1 for kw in keywords if kw in haystack)
            if score:
                scores[category] = score

        if not scores:
            return DEFAULT_CATEGORY

        return max(scores, key=scores.get)
