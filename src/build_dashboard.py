from __future__ import annotations

import json
from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import BarChart, DoughnutChart, LineChart, Reference
from openpyxl.utils import get_column_letter
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.table import Table, TableStyleInfo


BASE_DIR = Path(__file__).resolve().parents[1]
OUTPUT_DIR = BASE_DIR / "outputs"
DATA_PATH = OUTPUT_DIR / "dashboard_data.json"
WORKBOOK_PATH = OUTPUT_DIR / "olist_dashboard.xlsx"


BLUE = "12355B"
MID_BLUE = "174EA6"
LIGHT_BLUE = "EAF4FB"
ORANGE = "FFF7ED"
GRAY = "D9E2EC"


def as_rows(records: list[dict], headers: list[str]) -> list[list]:
    return [[record.get(header) for header in headers] for record in records]


def add_table(ws, name: str, headers: list[str], records: list[dict]) -> None:
    ws.append(headers)
    for row in as_rows(records, headers):
        ws.append(row)

    end_col = ws.max_column
    end_row = ws.max_row
    table = Table(displayName=name, ref=f"A1:{ws.cell(end_row, end_col).coordinate}")
    style = TableStyleInfo(
        name="TableStyleMedium2",
        showFirstColumn=False,
        showLastColumn=False,
        showRowStripes=True,
        showColumnStripes=False,
    )
    table.tableStyleInfo = style
    ws.add_table(table)
    ws.freeze_panes = "A2"

    for cell in ws[1]:
        cell.fill = PatternFill("solid", fgColor=MID_BLUE)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.alignment = Alignment(wrap_text=True)

    for column_cells in ws.columns:
        max_len = max(len(str(cell.value)) if cell.value is not None else 0 for cell in column_cells)
        ws.column_dimensions[column_cells[0].column_letter].width = min(max(max_len + 2, 11), 28)


def format_sheet(ws, number_formats: dict[str, str]) -> None:
    header_index = {cell.value: cell.column for cell in ws[1]}
    for header, number_format in number_formats.items():
        if header not in header_index:
            continue
        col = header_index[header]
        for row in range(2, ws.max_row + 1):
            ws.cell(row, col).number_format = number_format


def write_kpi(ws, row: int, col: int, label: str, value, number_format: str | None = None) -> None:
    label_cell = ws.cell(row=row, column=col, value=label)
    value_cell = ws.cell(row=row, column=col + 1, value=value)
    label_cell.font = Font(bold=True, color=BLUE)
    for cell in [label_cell, value_cell]:
        cell.fill = PatternFill("solid", fgColor="F8FAFC")
        cell.border = Border(bottom=Side(style="thin", color=GRAY))
        cell.alignment = Alignment(vertical="center")
    if number_format:
        value_cell.number_format = number_format


def build_dashboard(wb: Workbook, payload: dict) -> None:
    ws = wb.create_sheet("Dashboard", 0)
    ws.sheet_view.showGridLines = False

    ws.merge_cells("A1:N1")
    ws["A1"] = "Olist Brazilian E-Commerce Dashboard"
    ws["A1"].fill = PatternFill("solid", fgColor=BLUE)
    ws["A1"].font = Font(bold=True, color="FFFFFF", size=18)
    ws["A1"].alignment = Alignment(vertical="center")

    ws.merge_cells("A2:N2")
    ws["A2"] = (
        "Commercial orders exclude canceled/unavailable orders. "
        f"Period: {payload['kpis']['date_start']} to {payload['kpis']['date_end']}."
    )
    ws["A2"].font = Font(color="525252")

    kpis = payload["kpis"]
    write_kpi(ws, 4, 1, "Commercial Orders", kpis["commercial_orders"], "#,##0")
    write_kpi(ws, 4, 3, "Delivered Orders", kpis["delivered_orders"], "#,##0")
    write_kpi(ws, 5, 1, "Total Payment", kpis["revenue"], '"R$"#,##0')
    write_kpi(ws, 5, 3, "Average Order Value", kpis["aov"], '"R$"#,##0')
    write_kpi(ws, 6, 1, "Avg Review Score", kpis["avg_review_score"], "0.00")
    write_kpi(ws, 6, 3, "Late Delivery Rate", kpis["late_rate"], "0.0%")
    write_kpi(ws, 7, 1, "Repeat Customer Rate", kpis["repeat_customer_rate"], "0.0%")
    write_kpi(ws, 7, 3, "Top State Share", kpis["top_state_share"], "0.0%")

    findings = [
        ("Finding", "Value", "Implication"),
        ("Peak month", f"{kpis['top_month']} / R$ {kpis['top_month_revenue']:,.0f}", "Seasonality and campaign planning"),
        ("Top category", f"{kpis['top_category']} / {kpis['top_category_share']:.1%}", "Category management focus"),
        ("Credit card share", f"{kpis['credit_card_share']:.1%}", "Installment and checkout optimization"),
    ]
    for r_idx, row in enumerate(findings, start=4):
        for c_idx, value in enumerate(row, start=6):
            cell = ws.cell(r_idx, c_idx, value)
            cell.fill = PatternFill("solid", fgColor=ORANGE)
            cell.alignment = Alignment(wrap_text=True)
            if r_idx == 4:
                cell.font = Font(bold=True, color="9A3412")

    helper_specs = [
        ("Monthly", 10, 1, ["purchase_month", "revenue", "orders", "late_rate"], payload["monthly"]),
        ("State", 10, 6, ["customer_state", "revenue", "late_rate"], payload["state_top10"]),
        ("Category", 10, 10, ["category", "item_revenue", "avg_review_score"], payload["category_top10"]),
        ("Payment", 43, 1, ["payment_type", "payment_value", "payment_share"], payload["payment"]),
        ("Delivery", 43, 6, ["delivery_status", "avg_review_score", "avg_delivery_days"], payload["delivery_review"]),
    ]
    for _, start_row, start_col, headers, records in helper_specs:
        for offset, header in enumerate(headers):
            cell = ws.cell(start_row, start_col + offset, header)
            cell.fill = PatternFill("solid", fgColor=LIGHT_BLUE)
            cell.font = Font(bold=True, color=BLUE)
        for row_offset, record in enumerate(records, start=1):
            for col_offset, header in enumerate(headers):
                ws.cell(start_row + row_offset, start_col + col_offset, record.get(header))

    for col in range(1, 15):
        ws.column_dimensions[get_column_letter(col)].width = 16
    ws.freeze_panes = "A3"

    line = LineChart()
    line.title = "Monthly Payment Value"
    line.y_axis.numFmt = '"R$"#,##0'
    line.add_data(Reference(ws, min_col=2, min_row=10, max_row=10 + len(payload["monthly"])), titles_from_data=True)
    line.set_categories(Reference(ws, min_col=1, min_row=11, max_row=10 + len(payload["monthly"])))
    line.height = 8
    line.width = 15
    ws.add_chart(line, "A23")

    state_chart = BarChart()
    state_chart.title = "Top States by Payment Value"
    state_chart.y_axis.numFmt = '"R$"#,##0'
    state_chart.add_data(Reference(ws, min_col=7, min_row=10, max_row=10 + len(payload["state_top10"])), titles_from_data=True)
    state_chart.set_categories(Reference(ws, min_col=6, min_row=11, max_row=10 + len(payload["state_top10"])))
    state_chart.height = 8
    state_chart.width = 13
    ws.add_chart(state_chart, "F23")

    category_chart = BarChart()
    category_chart.title = "Top Categories by Item Revenue"
    category_chart.y_axis.numFmt = '"R$"#,##0'
    category_chart.add_data(Reference(ws, min_col=11, min_row=10, max_row=10 + len(payload["category_top10"])), titles_from_data=True)
    category_chart.set_categories(Reference(ws, min_col=10, min_row=11, max_row=10 + len(payload["category_top10"])))
    category_chart.height = 8
    category_chart.width = 15
    ws.add_chart(category_chart, "J23")

    payment_chart = DoughnutChart()
    payment_chart.title = "Payment Mix"
    payment_chart.add_data(Reference(ws, min_col=2, min_row=43, max_row=43 + len(payload["payment"])), titles_from_data=True)
    payment_chart.set_categories(Reference(ws, min_col=1, min_row=44, max_row=43 + len(payload["payment"])))
    payment_chart.height = 8
    payment_chart.width = 10
    ws.add_chart(payment_chart, "A55")

    delivery_chart = BarChart()
    delivery_chart.title = "Review Score by Delivery Status"
    delivery_chart.y_axis.numFmt = "0.00"
    delivery_chart.add_data(Reference(ws, min_col=7, min_row=43, max_row=43 + len(payload["delivery_review"])), titles_from_data=True)
    delivery_chart.set_categories(Reference(ws, min_col=6, min_row=44, max_row=43 + len(payload["delivery_review"])))
    delivery_chart.height = 8
    delivery_chart.width = 13
    ws.add_chart(delivery_chart, "F55")


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    payload = json.loads(DATA_PATH.read_text(encoding="utf-8"))

    wb = Workbook()
    wb.remove(wb.active)
    build_dashboard(wb, payload)

    sheets = [
        (
            "Monthly",
            ["purchase_month", "orders", "customers", "revenue", "item_revenue", "freight", "avg_order_value", "avg_review_score", "avg_delivery_days", "late_rate"],
            payload["monthly"],
            "MonthlySummary",
            {"revenue": '"R$"#,##0', "item_revenue": '"R$"#,##0', "freight": '"R$"#,##0', "avg_order_value": '"R$"#,##0', "avg_review_score": "0.00", "avg_delivery_days": "0.0", "late_rate": "0.0%"},
        ),
        (
            "State",
            ["customer_state", "orders", "customers", "revenue", "avg_order_value", "avg_review_score", "avg_delivery_days", "late_rate", "revenue_share"],
            payload["state_top10"],
            "StateTop10",
            {"revenue": '"R$"#,##0', "avg_order_value": '"R$"#,##0', "avg_review_score": "0.00", "avg_delivery_days": "0.0", "late_rate": "0.0%", "revenue_share": "0.0%"},
        ),
        (
            "Category",
            ["category", "orders", "items", "item_revenue", "freight", "avg_item_price", "avg_review_score", "avg_delivery_days", "late_rate", "revenue_share"],
            payload["category_top10"],
            "CategoryTop10",
            {"item_revenue": '"R$"#,##0', "freight": '"R$"#,##0', "avg_item_price": '"R$"#,##0', "avg_review_score": "0.00", "avg_delivery_days": "0.0", "late_rate": "0.0%", "revenue_share": "0.0%"},
        ),
        (
            "Payment",
            ["payment_type", "orders", "transactions", "payment_value", "avg_installments", "payment_share"],
            payload["payment"],
            "PaymentSummary",
            {"payment_value": '"R$"#,##0', "avg_installments": "0.0", "payment_share": "0.0%"},
        ),
        (
            "Delivery Review",
            ["delivery_status", "orders", "avg_review_score", "avg_delivery_days", "avg_late_days"],
            payload["delivery_review"],
            "DeliveryReview",
            {"avg_review_score": "0.00", "avg_delivery_days": "0.0", "avg_late_days": "0.0"},
        ),
        (
            "Profile",
            ["table", "rows", "columns", "missing_cells", "duplicate_rows"],
            payload["profile"],
            "DatasetProfile",
            {},
        ),
    ]

    for title, headers, records, table_name, formats in sheets:
        ws = wb.create_sheet(title)
        ws.sheet_view.showGridLines = False
        add_table(ws, table_name, headers, records)
        format_sheet(ws, formats)

    wb.save(WORKBOOK_PATH)
    print(f"Saved {WORKBOOK_PATH}")


if __name__ == "__main__":
    main()
