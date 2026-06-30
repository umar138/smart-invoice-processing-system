"""
exporter.py
-----------
DataExporter: exports invoice records / reports to Excel (.xlsx), CSV,
and an optional PDF summary report, with styled, multi-sheet Excel output.
"""

from datetime import datetime
from pathlib import Path

import pandas as pd
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

from app.config import settings
from app.logger import export_logger


class DataExporter:
    HEADER_FILL = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
    HEADER_FONT = Font(color="FFFFFF", bold=True)

    def _timestamped_name(self, prefix: str, ext: str) -> Path:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        return settings.EXPORT_DIR / f"{prefix}_{ts}.{ext}"

    def _style_sheet(self, worksheet, df: pd.DataFrame):
        for col_idx, col_name in enumerate(df.columns, start=1):
            cell = worksheet.cell(row=1, column=col_idx)
            cell.fill = self.HEADER_FILL
            cell.font = self.HEADER_FONT
            cell.alignment = Alignment(horizontal="center")
            max_len = max([len(str(col_name))] + [len(str(v)) for v in df[col_name].astype(str)])
            worksheet.column_dimensions[get_column_letter(col_idx)].width = min(max_len + 4, 45)
        worksheet.freeze_panes = "A2"

    def export_excel(self, sheets: dict, prefix: str = "invoice_export") -> str:
        """sheets: dict of {sheet_name: DataFrame}"""
        out_path = self._timestamped_name(prefix, "xlsx")
        with pd.ExcelWriter(out_path, engine="openpyxl") as writer:
            for name, df in sheets.items():
                safe_name = name[:31]
                (df if not df.empty else pd.DataFrame({"info": ["No data available"]})).to_excel(
                    writer, sheet_name=safe_name, index=False
                )
                self._style_sheet(writer.sheets[safe_name], df if not df.empty else pd.DataFrame({"info": ["No data"]}))
        export_logger.info(f"Excel export created: {out_path}")
        return str(out_path)

    def export_csv(self, df: pd.DataFrame, prefix: str = "invoice_export") -> str:
        out_path = self._timestamped_name(prefix, "csv")
        df.to_csv(out_path, index=False)
        export_logger.info(f"CSV export created: {out_path}")
        return str(out_path)

    def export_pdf_summary(self, stats: dict, prefix: str = "summary_report") -> str:
        """Bonus: generates a simple PDF summary report using reportlab."""
        from reportlab.lib.pagesizes import A4
        from reportlab.lib import colors
        from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
        from reportlab.lib.styles import getSampleStyleSheet

        out_path = self._timestamped_name(prefix, "pdf")
        doc = SimpleDocTemplate(str(out_path), pagesize=A4)
        styles = getSampleStyleSheet()
        elements = [
            Paragraph("Smart Invoice Processing — Financial Summary Report", styles["Title"]),
            Spacer(1, 12),
            Paragraph(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}", styles["Normal"]),
            Spacer(1, 20),
        ]

        data = [["Metric", "Value"]] + [[k.replace("_", " ").title(), str(v)] for k, v in stats.items()]
        table = Table(data, colWidths=[250, 200])
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F4E78")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F2F2F2")]),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        elements.append(table)
        doc.build(elements)
        export_logger.info(f"PDF summary export created: {out_path}")
        return str(out_path)
