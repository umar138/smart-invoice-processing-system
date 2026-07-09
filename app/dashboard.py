"""
dashboard.py
------------
Streamlit-based dashboard: upload invoices, browse/search/filter records,
view financial analytics with interactive charts, generate & download
reports, and review activity logs.

Run with: streamlit run app/dashboard.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import streamlit as st
import pandas as pd
import plotly.express as px
import requests

from app.config import settings
from app.processor import InvoiceProcessor
from app.database import db_manager
from app.reports import ReportGenerator
from app.exporter import DataExporter
from app.models import PaymentStatus

st.set_page_config(
    page_title="Smart Invoice Processing System",
    page_icon="🧾",
    layout="wide",
)

PRIMARY = "#1F4E78"
ACCENT  = "#2E8B57"

st.markdown(
    f"""
    <style>
    .stTabs [data-baseweb="tab"] {{ font-weight: 600; }}
    h1, h2, h3 {{ color: {PRIMARY}; }}
    .rate-box {{
        background: #1e3a5f;
        border-radius: 8px;
        padding: 8px 14px;
        font-size: 0.82rem;
        color: #a8d4f5;
        margin-bottom: 10px;
    }}
    </style>
    """,
    unsafe_allow_html=True,
)

# ───────────────────────────── Currency helpers ────────────────────────────

CURRENCIES = {
    "USD 🇺🇸": "USD",
    "PKR 🇵🇰": "PKR",
    "EUR 🇪🇺": "EUR",
    "GBP 🇬🇧": "GBP",
    "JPY 🇯🇵": "JPY",
    "AED 🇦🇪": "AED",
    "SAR 🇸🇦": "SAR",
    "INR 🇮🇳": "INR",
    "CNY 🇨🇳": "CNY",
    "CAD 🇨🇦": "CAD",
}

SYMBOLS = {
    "USD": "$", "PKR": "₨", "EUR": "€", "GBP": "£",
    "JPY": "¥", "AED": "د.إ", "SAR": "﷼",
    "INR": "₹", "CNY": "¥", "CAD": "CA$",
}

# Fallback rates (USD base) used when the live API is unavailable
FALLBACK_RATES = {
    "USD": 1.0,    "PKR": 278.5,  "EUR": 0.92,
    "GBP": 0.79,   "JPY": 149.5,  "AED": 3.67,
    "SAR": 3.75,   "INR": 83.2,   "CNY": 7.24,  "CAD": 1.36,
}

@st.cache_data(ttl=3600)
def fetch_rates() -> dict:
    """Live rates from exchangerate-api (free tier, no key needed)."""
    try:
        r = requests.get(
            "https://api.exchangerate-api.com/v4/latest/USD", timeout=5
        )
        if r.status_code == 200:
            return r.json().get("rates", FALLBACK_RATES)
    except Exception:
        pass
    return FALLBACK_RATES

def convert(amount: float, to: str, rates: dict) -> float:
    """Convert from USD to target currency."""
    return amount * rates.get(to, 1.0)

def fmt(amount: float, currency: str) -> str:
    sym = SYMBOLS.get(currency, currency + " ")
    return f"{sym}{amount:,.0f}" if currency == "JPY" else f"{sym}{amount:,.2f}"

# ───────────────────────────── App objects ─────────────────────────────────

processor  = InvoiceProcessor()
report_gen = ReportGenerator()
exporter   = DataExporter()

# ───────────────────────────── Header ─────────────────────────────────────

st.title("🧾 Smart Invoice Processing & Financial Document Automation")
st.caption(f"{settings.APP_NAME} · Environment: {settings.ENV}")

tabs = st.tabs(
    ["📊 Dashboard", "📤 Upload", "🔍 Search & Manage",
     "📑 Reports", "📁 Export", "🪵 Activity Logs"]
)

# ══════════════════════════════ DASHBOARD ══════════════════════════════════
with tabs[0]:

    # ── Currency selector ──────────────────────────────────────────────────
    rates = fetch_rates()

    col_cur, col_rate = st.columns([1, 3])
    with col_cur:
        selected_label = st.selectbox(
            "💱 Display Currency",
            list(CURRENCIES.keys()),
            index=0,
        )
    selected_cur = CURRENCIES[selected_label]

    # Show live rate vs USD
    rate_val = rates.get(selected_cur, 1.0)
    with col_rate:
        st.markdown(
            f'<div class="rate-box">Live rate: 1 USD = '
            f'<b>{rate_val:,.4f} {selected_cur}</b> '
            f'&nbsp;·&nbsp; Source: exchangerate-api.com '
            f'(cached 1 hr)</div>',
            unsafe_allow_html=True,
        )

    st.markdown("---")

    # ── Stats ──────────────────────────────────────────────────────────────
    with db_manager.session_scope() as session:
        stats  = db_manager.dashboard_stats(session)
        recent = [inv.to_dict() for inv in stats.pop("recent")]

    total_converted   = convert(stats["total_amount"],   selected_cur, rates)
    pending_converted = convert(stats["pending_amount"], selected_cur, rates)

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Total Invoices",    stats["total_invoices"])
    c2.metric("Total Vendors",     stats["total_vendors"])
    c3.metric("Total Amount",      fmt(total_converted,   selected_cur))
    c4.metric("Pending Amount",    fmt(pending_converted, selected_cur))
    c5.metric("Validation Errors", stats["validation_errors"])

    st.markdown("---")
    col_a, col_b = st.columns(2)

    with col_a:
        st.subheader("Vendor-wise Spend")
        vendor_df = report_gen.vendor_wise_report()
        if not vendor_df.empty:
            vendor_df["total_converted"] = vendor_df["total_amount"].apply(
                lambda x: convert(x, selected_cur, rates)
            )
            fig = px.bar(
                vendor_df.head(10),
                x="vendor",
                y="total_converted",
                color="total_converted",
                color_continuous_scale="Blues",
                labels={
                    "total_converted": f"Amount ({selected_cur})",
                    "vendor": "Vendor",
                },
            )
            fig.update_layout(showlegend=False, height=380)
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No invoice data yet — upload some invoices to see analytics.")

    with col_b:
        st.subheader("Payment Status Breakdown")
        with db_manager.session_scope() as session:
            all_inv = [i.to_dict() for i in db_manager.all_invoices(session)]
        df_all = pd.DataFrame(all_inv)
        if not df_all.empty:
            status_counts = df_all["payment_status"].value_counts().reset_index()
            status_counts.columns = ["status", "count"]
            fig2 = px.pie(
                status_counts, names="status", values="count", hole=0.45,
                color_discrete_sequence=px.colors.sequential.Teal,
            )
            fig2.update_layout(height=380)
            st.plotly_chart(fig2, use_container_width=True)
        else:
            st.info("No invoice data yet.")

    st.subheader("Tax Collected Over Time")
    tax_df = report_gen.tax_summary()
    if not tax_df.empty:
        tax_df["tax_converted"] = tax_df["total_tax"].apply(
            lambda x: convert(x, selected_cur, rates)
        )
        fig3 = px.line(
            tax_df, x="month", y="tax_converted", markers=True,
            color_discrete_sequence=[ACCENT],
            labels={"tax_converted": f"Tax ({selected_cur})", "month": "Month"},
        )
        st.plotly_chart(fig3, use_container_width=True)

    st.subheader("Recently Processed Invoices")
    if recent:
        st.dataframe(pd.DataFrame(recent), use_container_width=True, hide_index=True)
    else:
        st.info("Nothing processed yet.")

# ══════════════════════════════ UPLOAD ════════════════════════════════════
with tabs[1]:
    st.subheader("Upload Invoice(s)")
    uploaded_files = st.file_uploader(
        "Upload one or more invoice PDFs", type=["pdf"], accept_multiple_files=True
    )
    if uploaded_files and st.button("Process Invoices", type="primary"):
        results  = []
        progress = st.progress(0.0)
        for idx, uf in enumerate(uploaded_files):
            temp_path = settings.DATA_DIR / "tmp_upload"
            temp_path.mkdir(exist_ok=True)
            file_path = temp_path / uf.name
            with open(file_path, "wb") as f:
                f.write(uf.getbuffer())
            result = processor.process_file(str(file_path))
            results.append(result)
            progress.progress((idx + 1) / len(uploaded_files))

        for r in results:
            if r.success:
                if r.is_duplicate:
                    st.warning(f"⚠️ {r.file_name}: processed but flagged as a DUPLICATE invoice.")
                elif r.validation_status == "Valid":
                    st.success(f"✅ {r.file_name}: processed and validated successfully.")
                else:
                    st.warning(f"⚠️ {r.file_name}: processed with validation issues ({r.validation_status}).")
                if r.errors:
                    with st.expander(f"Details for {r.file_name}"):
                        for e in r.errors:
                            st.write(f"- {e}")
            else:
                st.error(f"❌ {r.file_name}: {r.message}")

# ══════════════════════════ SEARCH & MANAGE ═══════════════════════════════
with tabs[2]:
    st.subheader("Search & Filter Invoices")
    col1, col2, col3 = st.columns(3)
    inv_num = col1.text_input("Invoice Number")
    vendor  = col2.text_input("Vendor")
    status  = col3.selectbox("Payment Status", [""] + [s.value for s in PaymentStatus])

    col4, col5 = st.columns(2)
    min_amt = col4.number_input("Min Amount", value=0.0, step=10.0)
    max_amt = col5.number_input("Max Amount", value=0.0, step=10.0)

    if st.button("Search"):
        with db_manager.session_scope() as session:
            results = db_manager.search_invoices(
                session,
                invoice_number=inv_num or None,
                vendor_name=vendor or None,
                payment_status=status or None,
                min_amount=min_amt or None,
                max_amount=max_amt if max_amt > 0 else None,
            )
            st.session_state["search_results"] = [r.to_dict() for r in results]

    results = st.session_state.get("search_results", [])
    if results:
        df = pd.DataFrame(results)
        st.dataframe(df, use_container_width=True, hide_index=True)

        st.markdown("##### Update / Delete a record")
        ids         = df["id"].tolist()
        selected_id = st.selectbox("Select Invoice ID", ids)
        new_status  = st.selectbox(
            "New Payment Status", [s.value for s in PaymentStatus], key="upd_status"
        )
        col_u, col_d = st.columns(2)
        if col_u.button("Update Status"):
            with db_manager.session_scope() as session:
                db_manager.update_invoice(session, selected_id, payment_status=new_status)
                db_manager.log_activity(session, "INVOICE_UPDATED", f"id={selected_id} -> {new_status}")
            st.success(f"Invoice #{selected_id} updated to {new_status}")
        if col_d.button("Delete Invoice", type="secondary"):
            with db_manager.session_scope() as session:
                db_manager.delete_invoice(session, selected_id)
                db_manager.log_activity(session, "INVOICE_DELETED", f"id={selected_id}")
            st.success(f"Invoice #{selected_id} deleted")
    else:
        st.caption("Use the filters above and click Search.")

# ══════════════════════════════ REPORTS ═══════════════════════════════════
with tabs[3]:
    st.subheader("Business Reports")
    report_choice = st.selectbox(
        "Select report type",
        ["Daily Invoice Report", "Vendor-wise Report", "Tax Summary", "Outstanding Payments"],
    )
    if report_choice == "Daily Invoice Report":
        target = st.date_input("Date")
        df = report_gen.daily_report(target)
    elif report_choice == "Vendor-wise Report":
        df = report_gen.vendor_wise_report()
    elif report_choice == "Tax Summary":
        df = report_gen.tax_summary()
    else:
        df = report_gen.outstanding_payments()

    if df.empty:
        st.info("No data available for this report.")
    else:
        st.dataframe(df, use_container_width=True, hide_index=True)

# ══════════════════════════════ EXPORT ════════════════════════════════════
with tabs[4]:
    st.subheader("Export Data")
    fmt_choice = st.radio(
        "Choose format", ["Excel (.xlsx)", "CSV", "PDF Summary"], horizontal=True
    )
    if st.button("Generate Export"):
        with db_manager.session_scope() as session:
            invoices = db_manager.all_invoices(session)
            df       = pd.DataFrame([i.to_dict() for i in invoices])

        if fmt_choice.startswith("Excel"):
            path = exporter.export_excel({
                "All Invoices":        df,
                "Vendor Summary":      report_gen.vendor_wise_report(),
                "Tax Summary":         report_gen.tax_summary(),
                "Outstanding Payments": report_gen.outstanding_payments(),
            })
        elif fmt_choice == "CSV":
            path = exporter.export_csv(df)
        else:
            with db_manager.session_scope() as session:
                stats = db_manager.dashboard_stats(session)
            stats.pop("recent", None)
            path = exporter.export_pdf_summary(stats)

        with db_manager.session_scope() as session:
            db_manager.log_activity(session, "EXPORT", f"format={fmt_choice} path={path}")

        st.success(f"Export generated: {path}")
        with open(path, "rb") as f:
            st.download_button("Download File", f, file_name=Path(path).name)

# ══════════════════════════ ACTIVITY LOGS ═════════════════════════════════
with tabs[5]:
    st.subheader("Activity Logs")
    from app.models import ActivityLog
    with db_manager.session_scope() as session:
        logs = (
            session.query(ActivityLog)
            .order_by(ActivityLog.timestamp.desc())
            .limit(200)
            .all()
        )
        log_rows = [
            {"time": l.timestamp, "action": l.action,
             "success": l.success, "detail": l.detail}
            for l in logs
        ]
    if log_rows:
        st.dataframe(pd.DataFrame(log_rows), use_container_width=True, hide_index=True)
    else:
        st.info("No activity recorded yet.")