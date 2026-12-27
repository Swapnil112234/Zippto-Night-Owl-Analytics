# Zippto Night Owl — 12 Business Questions: Answers and Queries

**Analysis basis:** original dataset supplied with the assignment. Results below use cleaned order records, IST timestamps, canonical city names, test-order exclusion, and delivered orders for business KPIs. Refund rows are linked to the original order ID (refund IDs end in `-R`) and retained as negative GMV.

**Definitions:** Night = 00:00–03:59 IST; Day = 04:00–23:59 IST. Since launch = 28 September 2026, 00:00 IST. The source cost sheet defines net revenue as 22% of (GMV − discount) + delivery fee. Refund GMV is negative and reduces the goods-margin component.

Run `zippto_12_answers.py` from a folder containing the extracted source CSV/JSON files to reproduce the calculations.

## Answer table

| # | Business question | Calculated answer |
|---:|---|---|
| 1 | Delivered orders after cleaning, all 16 weeks | **316,981 orders** |
| 2 | Net GMV by city since launch, ranked | **1. Bengaluru ₹32,123,771.74**; **2. Mumbai ₹29,164,027.49**; **3. Gurugram ₹17,017,372.66**; **4. Hyderabad ₹16,815,852.52** |
| 3 | Share of since-launch orders that are night orders | **16.89%** (29,343 of 173,726) |
| 4 | AOV since launch | **Night ₹475.08**; **Day ₹575.30** |
| 5 | On-time percentage since launch | **Night 80.31%**; **Day 66.58%** |
| 6 | Contribution margin per order since launch | **Night −₹24.36**; **Day ₹94.88**. Night cost includes **896 store-nights** (16 night-enabled stores × 56 calendar nights), including zero-order store-nights; total store-night cost = **₹2,060,800**. |
| 7 | City with most negative night contribution margin per order | **Hyderabad: −₹54.67 per night order** |
| 8 | Night repeat rate | **85.72%** (7,687 of 8,968 customers with at least one night order placed 2+ night orders) |
| 9 | Refund rate (refunded GMV / GMV) | **Night 2.72%**; **Day 1.81%** |
| 10 | Duplicate order rows removed | **3,702 rows** |
| 11 | Raw rows with UTC (`Z`) timestamps | **102,224 rows** |
| 12 | Night orders per assigned user and lift | **Free delivery: 0.7467** (15,754 / 21,098); **Control: 0.6501** (13,589 / 20,902); **lift: +14.85%**. Welch two-sample test p-value = **1.66 × 10⁻¹⁰**; approximate 95% CI for the difference in mean night orders/user = **[0.0670, 0.1262]**. |

## Queries used

The following are the core pandas queries used by the reproducible Python script. The script includes the full cleaning and preparation steps needed to run them.

### Q1 — Delivered orders, all weeks
```python
q1 = delivered["order_id"].nunique()
```

### Q2 — Net GMV by city since launch
```python
q2 = (
    since_launch.groupby("city")["net_gmv"].sum()
    .sort_values(ascending=False)
)
```

### Q3 — Night order share
```python
q3 = (
    since_launch["is_night"].sum()
    / len(since_launch) * 100
)
```

### Q4 — AOV by night/day
```python
q4 = since_launch.groupby("period").agg(
    orders=("order_id", "nunique"),
    gmv=("gmv", "sum")
)
q4["aov"] = q4["gmv"] / q4["orders"]
```

### Q5 — On-time percentage
```python
since_launch["on_time"] = (
    since_launch["delivered_minutes"]
    <= since_launch["promised_minutes"]
)
q5 = since_launch.groupby("period")["on_time"].mean() * 100
```

### Q6 — Contribution margin per order
```python
since_launch["net_revenue"] = (
    0.22 * (
        since_launch["gmv"]
        - since_launch["discount"]
        + since_launch["refund_gmv"]
    )
    + since_launch["delivery_fee"]
)
since_launch["contribution_before_store_cost"] = (
    since_launch["net_revenue"]
    - since_launch["rider_cost"]
    - 7.0
)

night_cm_per_order = (
    night_orders["contribution_before_store_cost"].sum()
    - total_night_store_cost
) / len(night_orders)

day_cm_per_order = (
    day_orders["contribution_before_store_cost"].sum()
) / len(day_orders)
```

### Q7 — City with lowest night contribution margin/order
```python
q7 = night_orders.groupby("city").agg(
    night_orders=("order_id", "nunique"),
    contribution=("contribution_before_store_cost", "sum")
)
q7["store_cost"] = city_store_cost
q7["cm_per_night_order"] = (
    q7["contribution"] - q7["store_cost"]
) / q7["night_orders"]
q7 = q7.sort_values("cm_per_night_order")
```

### Q8 — Night repeat rate
```python
night_counts = night_orders.groupby("customer_id")["order_id"].nunique()
q8 = night_counts.ge(2).mean() * 100
```

### Q9 — Refund rate by night/day
```python
q9 = since_launch.groupby("period").apply(
    lambda g: abs(g["refund_gmv"].sum()) / g["gmv"].sum() * 100,
    include_groups=False
)
```

### Q10 — Duplicate rows removed
```python
q10 = orders_raw["order_id"].duplicated().sum()
```

### Q11 — Raw UTC timestamp rows
```python
q11 = orders_raw["created_at"].astype(str).str.endswith("Z").sum()
```

### Q12 — Experiment night orders per assigned user and lift
```python
experiment_users = assignment.merge(
    night_orders.groupby("customer_id")["order_id"].nunique()
    .rename("night_orders"),
    on="customer_id", how="left"
)
experiment_users["night_orders"] = (
    experiment_users["night_orders"].fillna(0)
)
q12 = experiment_users.groupby("experiment_group").agg(
    assigned_users=("customer_id", "nunique"),
    night_orders=("night_orders", "sum")
)
q12["night_orders_per_assigned_user"] = (
    q12["night_orders"] / q12["assigned_users"]
)
lift_pct = (
    q12.loc["free_delivery", "night_orders_per_assigned_user"]
    / q12.loc["control", "night_orders_per_assigned_user"] - 1
) * 100
```

## Interpretation and caveats

- The night contribution margin is negative after allocating the full night store cost across all night orders, including store-nights with no orders. Day contribution margin is positive.
- Hyderabad has the lowest city-level night contribution margin per order after allocating its night-enabled store costs.
- The free-delivery group has a higher average number of night orders per assigned user in this dataset. The reported Welch test compares user-level night-order counts; it does **not** by itself complete the assignment's full experiment readout. The report still needs balance/randomization checks, conversion, frequency, AOV and margin comparisons, plus week-by-week novelty analysis.
- The duplicate count is calculated as repeated `order_id` rows beyond the first. Duplicate resolution prefers `app` over `legacy_pos`.
- UTC timestamp count is measured on raw rows before deduplication.
- This file is the answer-and-query artifact. The full script contains the preprocessing and calculation logic; include it in the public repository alongside the notebook/report.
