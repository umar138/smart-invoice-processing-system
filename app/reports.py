"""
reports.py
----------
ReportGenerator: produces business reports (daily, monthly, vendor-wise,
tax summary, outstanding payments) as pandas DataFrames, which can then be
rendered to the dashboard or handed to the Exporter for Excel/CSV/PDF output.
"""

from datetime import date, datetime, timedelta
from typing import Optional

import pandas as pd

from app.database import db_manager
from app.models import PaymentStatus


class ReportGenerator:
    def _invoices_to_df(self, invoices) -> pd.DataFrame:
        rows = [inv.to_dict() for inv in invoices]
        df = pd.DataFrame(rows)
        if not df.empty:
            df["invoice_date"] = pd.to_datetime(df["invoice_date"], errors="coerce")
            df["due_date"] = pd.to_datetime(df["due_date"], errors="coerce")
        return df

    def _all_df(self) -> pd.DataFrame:
        with db_manager.session_scope() as session:
            invoices = db_manager.all_invoices(session)
            return self._invoices_to_df(invoices)

    def daily_report(self, target_date: Optional[date] = None) -> pd.DataFrame:
        target_date = target_date or date.today()
        df = self._all_df()
        if df.empty:
            return df
        mask = df["invoice_date"].dt.date == target_date
        return df[mask].sort_values("invoice_date")

    def monthly_summary(self, year: int, month: int) -> pd.DataFrame:
        df = self._all_df()
        if df.empty:
            return df
        mask = (df["invoice_date"].dt.year == year) & (df["invoice_date"].dt.month == month)
        monthly = df[mask]
        if monthly.empty:
            return monthly
        summary = (
            monthly.groupby(monthly["invoice_date"].dt.date)
            .agg(
                invoice_count=("id", "count"),
                total_amount=("total_amount", "sum"),
                tax_amount=("tax_amount", "sum"),
            )
            .reset_index()
            .rename(columns={"invoice_date": "date"})
        )
        return summary

    def vendor_wise_report(self) -> pd.DataFrame:
        df = self._all_df()
        if df.empty:
            return df
        return (
            df.groupby("vendor")
            .agg(
                invoice_count=("id", "count"),
                total_amount=("total_amount", "sum"),
                tax_amount=("tax_amount", "sum"),
                avg_invoice_value=("total_amount", "mean"),
            )
            .reset_index()
            .sort_values("total_amount", ascending=False)
        )

    def tax_summary(self) -> pd.DataFrame:
        df = self._all_df()
        if df.empty:
            return df
        df["month"] = df["invoice_date"].dt.to_period("M").astype(str)
        return (
            df.groupby("month")
            .agg(total_tax=("tax_amount", "sum"), total_amount=("total_amount", "sum"))
            .reset_index()
            .sort_values("month")
        )

    def outstanding_payments(self) -> pd.DataFrame:
        df = self._all_df()
        if df.empty:
            return df
        mask = df["payment_status"].isin([PaymentStatus.PENDING.value, PaymentStatus.OVERDUE.value])
        outstanding = df[mask].copy()
        if outstanding.empty:
            return outstanding
        today = pd.Timestamp(date.today())
        outstanding["days_overdue"] = (today - outstanding["due_date"]).dt.days.clip(lower=0)
        return outstanding.sort_values("days_overdue", ascending=False)
