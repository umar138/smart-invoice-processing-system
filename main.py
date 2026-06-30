"""
main.py
-------
Command-line interface for the Smart Invoice Processing System.
Provides upload, search, export, and report commands so the system can be
used fully without the dashboard.

Usage examples:
    python main.py upload invoice1.pdf invoice2.pdf
    python main.py upload-dir ./sample_invoices
    python main.py search --vendor "Acme"
    python main.py report vendor
    python main.py export excel
    python main.py dashboard-stats
"""

import argparse
import sys

from app.processor import InvoiceProcessor
from app.database import db_manager
from app.reports import ReportGenerator
from app.exporter import DataExporter


def cmd_upload(args):
    processor = InvoiceProcessor()
    results = processor.process_batch(args.files)
    _print_results(results)


def cmd_upload_dir(args):
    processor = InvoiceProcessor()
    results = processor.process_directory(args.directory)
    _print_results(results)


def _print_results(results):
    ok = sum(1 for r in results if r.success)
    print(f"\nProcessed {len(results)} file(s): {ok} succeeded, {len(results) - ok} failed.\n")
    for r in results:
        status = "OK" if r.success else "FAILED"
        print(f"[{status}] {r.file_name} -> {r.message}"
              + (f" (validation: {r.validation_status})" if r.validation_status else ""))
        if r.errors:
            for e in r.errors:
                print(f"    - {e}")


def cmd_search(args):
    with db_manager.session_scope() as session:
        results = db_manager.search_invoices(
            session,
            invoice_number=args.invoice_number,
            vendor_name=args.vendor,
            payment_status=args.status,
            min_amount=args.min_amount,
            max_amount=args.max_amount,
        )
        print(f"Found {len(results)} invoice(s):")
        for inv in results:
            print(f"  #{inv.id} | {inv.invoice_number} | {inv.vendor.name} | "
                  f"{inv.total_amount} {inv.currency} | {inv.payment_status.value}")


def cmd_report(args):
    rg = ReportGenerator()
    mapping = {
        "daily": rg.daily_report,
        "vendor": rg.vendor_wise_report,
        "tax": rg.tax_summary,
        "outstanding": rg.outstanding_payments,
    }
    df = mapping[args.type]()
    if df.empty:
        print("No data available for this report.")
    else:
        print(df.to_string(index=False))


def cmd_export(args):
    rg = ReportGenerator()
    exporter = DataExporter()
    with db_manager.session_scope() as session:
        import pandas as pd
        invoices = db_manager.all_invoices(session)
        df = pd.DataFrame([i.to_dict() for i in invoices])

    if args.format == "excel":
        path = exporter.export_excel({
            "All Invoices": df,
            "Vendor Summary": rg.vendor_wise_report(),
            "Tax Summary": rg.tax_summary(),
            "Outstanding Payments": rg.outstanding_payments(),
        })
    elif args.format == "csv":
        path = exporter.export_csv(df)
    else:
        with db_manager.session_scope() as session:
            stats = db_manager.dashboard_stats(session)
        stats.pop("recent", None)
        path = exporter.export_pdf_summary(stats)

    print(f"Export created at: {path}")


def cmd_stats(args):
    with db_manager.session_scope() as session:
        stats = db_manager.dashboard_stats(session)
    print("Dashboard Stats:")
    for k, v in stats.items():
        if k == "recent":
            continue
        print(f"  {k}: {v}")


def build_parser():
    parser = argparse.ArgumentParser(description="Smart Invoice Processing System CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_upload = sub.add_parser("upload", help="Upload and process one or more invoice PDFs")
    p_upload.add_argument("files", nargs="+")
    p_upload.set_defaults(func=cmd_upload)

    p_upload_dir = sub.add_parser("upload-dir", help="Process all PDFs in a directory")
    p_upload_dir.add_argument("directory")
    p_upload_dir.set_defaults(func=cmd_upload_dir)

    p_search = sub.add_parser("search", help="Search/filter invoices")
    p_search.add_argument("--invoice-number", dest="invoice_number")
    p_search.add_argument("--vendor")
    p_search.add_argument("--status")
    p_search.add_argument("--min-amount", type=float, dest="min_amount")
    p_search.add_argument("--max-amount", type=float, dest="max_amount")
    p_search.set_defaults(func=cmd_search)

    p_report = sub.add_parser("report", help="Generate a report")
    p_report.add_argument("type", choices=["daily", "vendor", "tax", "outstanding"])
    p_report.set_defaults(func=cmd_report)

    p_export = sub.add_parser("export", help="Export invoice data")
    p_export.add_argument("format", choices=["excel", "csv", "pdf"])
    p_export.set_defaults(func=cmd_export)

    p_stats = sub.add_parser("dashboard-stats", help="Show dashboard summary stats")
    p_stats.set_defaults(func=cmd_stats)

    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    sys.exit(main() or 0)
