# Olist Brazilian E-Commerce Analysis

End-to-end analysis project for the public Olist Brazilian e-commerce dataset from Kaggle. The project cleans and joins the order, customer, product, seller, payment, review, and logistics tables, then produces business KPIs, reusable summary tables, a Chinese analysis report, and an Excel dashboard.

![Dashboard preview](outputs/olist_dashboard_preview.png)

## Highlights

- Period covered: 2016-09-04 to 2018-10-17
- Commercial orders analyzed: 98,207
- Total payment value: R$15.7M
- Top customer state: SP, about 37.4% of payment value
- Credit card share: about 78.5% of payment value
- Delivery lateness has a clear rating impact: on-time/early orders average 4.29 stars vs. 2.57 for late orders

## Repository Structure

```text
.
+-- data/
|   +-- raw/                         # Place Kaggle CSV files here; ignored by Git
+-- outputs/
|   +-- olist_dashboard.xlsx          # Final Excel dashboard
|   +-- olist_dashboard_preview.png   # Dashboard preview image
|   +-- olist_analysis_report.md      # Generated Chinese analysis report
|   +-- summary_tables/               # Generated aggregate CSV tables
+-- reports/
|   +-- olist_analysis_report.md      # Report copy for GitHub browsing
+-- src/
|   +-- download_data.py              # Optional Kaggle public dataset downloader
|   +-- run_olist_project.py          # Data cleaning, modeling, summaries, report
|   +-- build_dashboard.py            # Portable Python Excel dashboard builder
+-- requirements.txt
+-- README.md
```

## Data

Dataset source: [Olist Brazilian E-Commerce Public Dataset on Kaggle](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce/data).

Raw CSV files are not committed because they are large and should remain reproducible from the source. To run the project, place the extracted Kaggle CSV files in `data/raw/`.

Expected files:

```text
olist_customers_dataset.csv
olist_geolocation_dataset.csv
olist_order_items_dataset.csv
olist_order_payments_dataset.csv
olist_order_reviews_dataset.csv
olist_orders_dataset.csv
olist_products_dataset.csv
olist_sellers_dataset.csv
product_category_name_translation.csv
```

## Reproduce Locally

1. Create and activate a Python environment.

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

2. Download the dataset.

```bash
python src/download_data.py
```

If the Kaggle direct download is unavailable, download the dataset manually from Kaggle and extract the CSV files into `data/raw/`.

3. Run the analysis pipeline.

```bash
python src/run_olist_project.py
```

4. Build the Excel dashboard.

```bash
python src/build_dashboard.py
```

Outputs will be written to `outputs/`.

## Main Outputs

- [`outputs/olist_dashboard.xlsx`](outputs/olist_dashboard.xlsx): Excel workbook with KPI dashboard and supporting summary tabs
- [`reports/olist_analysis_report.md`](reports/olist_analysis_report.md): Chinese business analysis report
- [`outputs/summary_tables`](outputs/summary_tables): CSV tables for monthly, state, category, payment, delivery, repeat customer, and data profile summaries

## Method Notes

- Revenue uses `payment_value` from the payments table.
- Item revenue uses `price` from the order items table.
- Core commercial metrics exclude `canceled` and `unavailable` orders.
- Delivery duration and late-rate metrics are most reliable for delivered orders with valid delivery timestamps.
- The dataset does not include profit, inventory, ad spend, or real-time operating cost, so this is a revenue and customer experience analysis rather than a profit model.
