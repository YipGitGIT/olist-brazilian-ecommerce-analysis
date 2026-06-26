from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd


BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data" / "raw"
if not (DATA_DIR / "olist_orders_dataset.csv").exists():
    DATA_DIR = BASE_DIR / "work" / "data"
OUTPUT_DIR = BASE_DIR / "outputs"
SUMMARY_DIR = OUTPUT_DIR / "summary_tables"


def money(value: float) -> str:
    return f"R$ {value:,.0f}"


def pct(value: float, decimals: int = 1) -> str:
    if pd.isna(value):
        return "n/a"
    return f"{value * 100:.{decimals}f}%"


def read_data() -> dict[str, pd.DataFrame]:
    files = {
        "customers": "olist_customers_dataset.csv",
        "geolocation": "olist_geolocation_dataset.csv",
        "items": "olist_order_items_dataset.csv",
        "payments": "olist_order_payments_dataset.csv",
        "reviews": "olist_order_reviews_dataset.csv",
        "orders": "olist_orders_dataset.csv",
        "products": "olist_products_dataset.csv",
        "sellers": "olist_sellers_dataset.csv",
        "translation": "product_category_name_translation.csv",
    }
    return {name: pd.read_csv(DATA_DIR / file_name) for name, file_name in files.items()}


def build_profile(data: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows = []
    for name, df in data.items():
        rows.append(
            {
                "table": name,
                "rows": len(df),
                "columns": len(df.columns),
                "missing_cells": int(df.isna().sum().sum()),
                "duplicate_rows": int(df.duplicated().sum()),
            }
        )
    return pd.DataFrame(rows).sort_values("table")


def prepare_model(data: dict[str, pd.DataFrame]) -> tuple[pd.DataFrame, pd.DataFrame]:
    orders = data["orders"].copy()
    for col in [
        "order_purchase_timestamp",
        "order_approved_at",
        "order_delivered_carrier_date",
        "order_delivered_customer_date",
        "order_estimated_delivery_date",
    ]:
        orders[col] = pd.to_datetime(orders[col], errors="coerce")

    payments = (
        data["payments"]
        .groupby("order_id", as_index=False)
        .agg(
            payment_value=("payment_value", "sum"),
            payment_installments=("payment_installments", "max"),
            payment_transactions=("payment_sequential", "count"),
        )
    )

    reviews = (
        data["reviews"]
        .assign(
            has_review_comment=lambda x: x["review_comment_message"].notna()
            | x["review_comment_title"].notna()
        )
        .groupby("order_id", as_index=False)
        .agg(
            review_score=("review_score", "mean"),
            review_count=("review_id", "nunique"),
            has_review_comment=("has_review_comment", "max"),
        )
    )

    products = data["products"].merge(
        data["translation"], on="product_category_name", how="left"
    )
    products["category"] = products["product_category_name_english"].fillna(
        products["product_category_name"]
    )
    products["category"] = products["category"].fillna("unknown")

    item_detail = (
        data["items"]
        .merge(products[["product_id", "category"]], on="product_id", how="left")
        .merge(
            orders[
                [
                    "order_id",
                    "customer_id",
                    "order_status",
                    "order_purchase_timestamp",
                    "order_delivered_customer_date",
                    "order_estimated_delivery_date",
                ]
            ],
            on="order_id",
            how="left",
        )
        .merge(data["customers"][["customer_id", "customer_state"]], on="customer_id", how="left")
        .merge(reviews[["order_id", "review_score"]], on="order_id", how="left")
    )
    item_detail["purchase_month"] = item_detail["order_purchase_timestamp"].dt.to_period("M").astype(str)
    item_detail["delivery_days"] = (
        item_detail["order_delivered_customer_date"] - item_detail["order_purchase_timestamp"]
    ).dt.total_seconds() / 86400
    item_detail["late_days"] = (
        item_detail["order_delivered_customer_date"] - item_detail["order_estimated_delivery_date"]
    ).dt.total_seconds() / 86400
    item_detail["is_late"] = item_detail["late_days"] > 0

    item_agg = (
        item_detail.groupby("order_id", as_index=False)
        .agg(
            item_revenue=("price", "sum"),
            freight_value=("freight_value", "sum"),
            item_count=("order_item_id", "count"),
            product_count=("product_id", "nunique"),
            seller_count=("seller_id", "nunique"),
        )
    )

    order_model = (
        orders.merge(data["customers"], on="customer_id", how="left")
        .merge(payments, on="order_id", how="left")
        .merge(reviews, on="order_id", how="left")
        .merge(item_agg, on="order_id", how="left")
    )
    order_model["purchase_month"] = order_model["order_purchase_timestamp"].dt.to_period("M").astype(str)
    order_model["purchase_year"] = order_model["order_purchase_timestamp"].dt.year
    order_model["delivery_days"] = (
        order_model["order_delivered_customer_date"] - order_model["order_purchase_timestamp"]
    ).dt.total_seconds() / 86400
    order_model["approval_hours"] = (
        order_model["order_approved_at"] - order_model["order_purchase_timestamp"]
    ).dt.total_seconds() / 3600
    order_model["late_days"] = (
        order_model["order_delivered_customer_date"] - order_model["order_estimated_delivery_date"]
    ).dt.total_seconds() / 86400
    order_model["is_late"] = order_model["late_days"] > 0
    order_model["commercial_order"] = ~order_model["order_status"].isin(["canceled", "unavailable"])

    return order_model, item_detail


def create_summaries(order_model: pd.DataFrame, item_detail: pd.DataFrame) -> dict[str, pd.DataFrame]:
    commercial = order_model[order_model["commercial_order"]].copy()
    delivered = order_model[order_model["order_status"].eq("delivered")].copy()

    monthly = (
        commercial.groupby("purchase_month", as_index=False)
        .agg(
            orders=("order_id", "nunique"),
            customers=("customer_unique_id", "nunique"),
            revenue=("payment_value", "sum"),
            item_revenue=("item_revenue", "sum"),
            freight=("freight_value", "sum"),
            avg_order_value=("payment_value", "mean"),
            avg_review_score=("review_score", "mean"),
            avg_delivery_days=("delivery_days", "mean"),
            late_rate=("is_late", "mean"),
        )
        .sort_values("purchase_month")
    )

    state = (
        commercial.groupby("customer_state", as_index=False)
        .agg(
            orders=("order_id", "nunique"),
            customers=("customer_unique_id", "nunique"),
            revenue=("payment_value", "sum"),
            avg_order_value=("payment_value", "mean"),
            avg_review_score=("review_score", "mean"),
            avg_delivery_days=("delivery_days", "mean"),
            late_rate=("is_late", "mean"),
        )
        .sort_values("revenue", ascending=False)
    )
    state["revenue_share"] = state["revenue"] / state["revenue"].sum()

    item_commercial = item_detail[~item_detail["order_status"].isin(["canceled", "unavailable"])].copy()
    category = (
        item_commercial.groupby("category", as_index=False)
        .agg(
            orders=("order_id", "nunique"),
            items=("order_item_id", "count"),
            item_revenue=("price", "sum"),
            freight=("freight_value", "sum"),
            avg_item_price=("price", "mean"),
            avg_review_score=("review_score", "mean"),
            avg_delivery_days=("delivery_days", "mean"),
            late_rate=("is_late", "mean"),
        )
        .sort_values("item_revenue", ascending=False)
    )
    category["revenue_share"] = category["item_revenue"] / category["item_revenue"].sum()

    payment_base = data_payments = pd.read_csv(DATA_DIR / "olist_order_payments_dataset.csv")
    payment_status = order_model[["order_id", "commercial_order"]]
    payments = payment_base.merge(payment_status, on="order_id", how="left")
    payments = payments[payments["commercial_order"].fillna(False)]
    payment = (
        payments.groupby("payment_type", as_index=False)
        .agg(
            orders=("order_id", "nunique"),
            transactions=("payment_sequential", "count"),
            payment_value=("payment_value", "sum"),
            avg_installments=("payment_installments", "mean"),
        )
        .sort_values("payment_value", ascending=False)
    )
    payment["payment_share"] = payment["payment_value"] / payment["payment_value"].sum()

    delivery_review = (
        delivered.assign(
            delivery_status=np.where(delivered["is_late"], "Late", "On time / early")
        )
        .groupby("delivery_status", as_index=False)
        .agg(
            orders=("order_id", "nunique"),
            avg_review_score=("review_score", "mean"),
            avg_delivery_days=("delivery_days", "mean"),
            avg_late_days=("late_days", "mean"),
        )
        .sort_values("delivery_status")
    )

    repeat = (
        commercial.groupby("customer_unique_id", as_index=False)
        .agg(orders=("order_id", "nunique"), revenue=("payment_value", "sum"))
    )
    repeat_summary = pd.DataFrame(
        [
            {
                "metric": "customers",
                "value": repeat["customer_unique_id"].nunique(),
            },
            {
                "metric": "repeat_customers",
                "value": int((repeat["orders"] > 1).sum()),
            },
            {
                "metric": "repeat_customer_rate",
                "value": float((repeat["orders"] > 1).mean()),
            },
            {
                "metric": "orders_from_repeat_customers",
                "value": int(repeat.loc[repeat["orders"] > 1, "orders"].sum()),
            },
            {
                "metric": "revenue_from_repeat_customers",
                "value": float(repeat.loc[repeat["orders"] > 1, "revenue"].sum()),
            },
        ]
    )

    return {
        "monthly_summary": monthly,
        "state_summary": state,
        "category_summary": category,
        "payment_summary": payment,
        "delivery_review_summary": delivery_review,
        "repeat_summary": repeat_summary,
    }


def write_csvs(profile: pd.DataFrame, summaries: dict[str, pd.DataFrame]) -> None:
    SUMMARY_DIR.mkdir(parents=True, exist_ok=True)
    profile.to_csv(SUMMARY_DIR / "dataset_profile.csv", index=False)
    for name, df in summaries.items():
        df.to_csv(SUMMARY_DIR / f"{name}.csv", index=False)


def build_report(
    order_model: pd.DataFrame,
    summaries: dict[str, pd.DataFrame],
    profile: pd.DataFrame,
) -> dict:
    commercial = order_model[order_model["commercial_order"]].copy()
    delivered = order_model[order_model["order_status"].eq("delivered")].copy()
    monthly = summaries["monthly_summary"]
    state = summaries["state_summary"]
    category = summaries["category_summary"]
    payment = summaries["payment_summary"]
    delivery_review = summaries["delivery_review_summary"]
    repeat = summaries["repeat_summary"].set_index("metric")["value"]

    top_month = monthly.loc[monthly["revenue"].idxmax()]
    top_state = state.iloc[0]
    top5_state_share = state.head(5)["revenue_share"].sum()
    top_category = category.iloc[0]
    top10_category_share = category.head(10)["revenue_share"].sum()
    credit = payment[payment["payment_type"].eq("credit_card")].iloc[0]

    late_review = delivery_review.loc[delivery_review["delivery_status"].eq("Late"), "avg_review_score"].iloc[0]
    ontime_review = delivery_review.loc[
        delivery_review["delivery_status"].eq("On time / early"), "avg_review_score"
    ].iloc[0]

    kpis = {
        "orders_total": int(order_model["order_id"].nunique()),
        "commercial_orders": int(commercial["order_id"].nunique()),
        "delivered_orders": int(delivered["order_id"].nunique()),
        "date_start": str(order_model["order_purchase_timestamp"].min().date()),
        "date_end": str(order_model["order_purchase_timestamp"].max().date()),
        "customers": int(commercial["customer_unique_id"].nunique()),
        "revenue": float(commercial["payment_value"].sum()),
        "item_revenue": float(commercial["item_revenue"].sum()),
        "freight": float(commercial["freight_value"].sum()),
        "aov": float(commercial["payment_value"].mean()),
        "avg_review_score": float(commercial["review_score"].mean()),
        "avg_delivery_days": float(delivered["delivery_days"].mean()),
        "late_rate": float(delivered["is_late"].mean()),
        "repeat_customer_rate": float(repeat["repeat_customer_rate"]),
        "repeat_customers": int(repeat["repeat_customers"]),
        "top_month": str(top_month["purchase_month"]),
        "top_month_revenue": float(top_month["revenue"]),
        "top_state": str(top_state["customer_state"]),
        "top_state_share": float(top_state["revenue_share"]),
        "top5_state_share": float(top5_state_share),
        "top_category": str(top_category["category"]),
        "top_category_share": float(top_category["revenue_share"]),
        "top10_category_share": float(top10_category_share),
        "credit_card_share": float(credit["payment_share"]),
        "late_review_score": float(late_review),
        "ontime_review_score": float(ontime_review),
    }

    report = f"""# Olist Brazilian E-Commerce 数据分析项目

## 项目范围

数据来自 Kaggle / Olist Brazilian E-Commerce Public Dataset，覆盖 {kpis['date_start']} 至 {kpis['date_end']} 的巴西电商订单、客户、商品、卖家、支付、评价与物流记录。本项目把取消和不可用订单排除在核心商业指标之外，并对已送达订单单独计算物流时效。

## 数据概览

- 原始订单数：{kpis['orders_total']:,}
- 商业订单数：{kpis['commercial_orders']:,}
- 已送达订单数：{kpis['delivered_orders']:,}
- 唯一客户数：{kpis['customers']:,}
- 原始表数量：{len(profile)}

## 核心指标

- 总支付额：{money(kpis['revenue'])}
- 商品销售额：{money(kpis['item_revenue'])}
- 运费收入：{money(kpis['freight'])}
- 平均订单金额：{money(kpis['aov'])}
- 平均评分：{kpis['avg_review_score']:.2f} / 5
- 已送达订单平均配送时长：{kpis['avg_delivery_days']:.1f} 天
- 已送达订单逾期率：{pct(kpis['late_rate'])}
- 复购客户率：{pct(kpis['repeat_customer_rate'])}

## 关键发现

1. 收入高峰出现在 {kpis['top_month']}，当月支付额为 {money(kpis['top_month_revenue'])}。整体交易在 2017 年后明显放量，2018 年维持高位，但数据在 2018-09 之后不完整，不适合直接推断全年走势。
2. 区域高度集中：{kpis['top_state']} 是最大客户州，贡献 {pct(kpis['top_state_share'])} 的支付额；前 5 个州合计贡献 {pct(kpis['top5_state_share'])}。
3. 品类贡献同样集中：第一大品类 `{kpis['top_category']}` 贡献 {pct(kpis['top_category_share'])} 的商品销售额，前 10 个品类合计贡献 {pct(kpis['top10_category_share'])}。
4. 信用卡是主导支付方式，贡献 {pct(kpis['credit_card_share'])} 的支付额。这说明分期与信用卡体验会直接影响转化和客单价。
5. 物流体验显著影响评分：准时/提前送达订单平均评分为 {kpis['ontime_review_score']:.2f}，逾期订单平均评分降至 {kpis['late_review_score']:.2f}。
6. 复购偏弱，复购客户仅 {kpis['repeat_customers']:,} 人，占 {pct(kpis['repeat_customer_rate'])}。Olist 在该期间更像强获客型平台，后续增长需要会员、补货提醒或品类交叉销售来提升留存。

## 业务建议

- 优先治理高收入州和高收入品类中的逾期配送，因为这部分改善会同时影响收入和评分。
- 对信用卡和分期用户做客单价分层运营，测试免息分期门槛、组合购和高价品类推荐。
- 围绕复购率低的问题建立客户生命周期运营，例如首单后 30/60/90 天召回、同品类补货、跨品类推荐。
- 对头部品类建立更细的卖家履约监控，把配送时长、逾期率和评分纳入卖家管理。

## 产出文件

- `olist_dashboard.xlsx`：Excel 仪表板与核心汇总表
- `summary_tables/*.csv`：可复用汇总数据
- `run_olist_project.py`：清洗、建模和报告生成脚本
- `build_dashboard.py`：Excel 仪表板生成脚本

## 口径说明

- `revenue` 使用订单支付表中的 `payment_value`。
- `item_revenue` 使用订单商品表中的 `price`。
- 核心商业指标排除 `canceled` 与 `unavailable` 订单。
- 配送时长和逾期率只对有送达时间的订单具有完整解释力。
- 数据集为历史样本，不包含营销花费、利润、库存和实时运营成本，因此不能直接作为利润模型。
"""
    (OUTPUT_DIR / "olist_analysis_report.md").write_text(report, encoding="utf-8")

    def clean_records(df: pd.DataFrame) -> list[dict]:
        clean = df.replace([np.inf, -np.inf], np.nan)
        clean = clean.astype(object).where(pd.notna(clean), None)
        return clean.to_dict(orient="records")

    dashboard_payload = {
        "kpis": kpis,
        "monthly": clean_records(monthly),
        "state_top10": clean_records(state.head(10)),
        "category_top10": clean_records(category.head(10)),
        "payment": clean_records(payment),
        "delivery_review": clean_records(delivery_review),
        "profile": clean_records(profile),
    }
    (OUTPUT_DIR / "dashboard_data.json").write_text(
        json.dumps(dashboard_payload, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )
    return dashboard_payload


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    data = read_data()
    profile = build_profile(data)
    order_model, item_detail = prepare_model(data)
    summaries = create_summaries(order_model, item_detail)
    write_csvs(profile, summaries)
    build_report(order_model, summaries, profile)
    print("Olist project analysis complete.")


if __name__ == "__main__":
    main()
