# Zippto Night Owl: 12 business questions, answers and queries

Night = 00:00 to 04:00 IST. Since launch = 28 September 2026 onwards. Queries are DuckDB SQL; run the cleaning block first.

**Refund treatment (questions 6 and 7):** the cost sheet defines net revenue as 22% of (GMV − discount) + delivery fee and does not mention refunds, so the main figures do not deduct them. If 22% of refunded GMV is also deducted, night is −₹24.36, day ₹94.88 and Hyderabad −₹54.67. If refunds are deducted in full, night is −₹34.44 and day ₹86.76. Night orders lose money under all three.

### Cleaning block

```sql
-- Zippto Night Owl: cleaning and the 12 queries (DuckDB). Run from the folder holding the CSV files.
CREATE OR REPLACE TABLE raw AS SELECT * FROM read_csv('orders.csv', header=true, all_varchar=true);
CREATE OR REPLACE TABLE dedup AS
SELECT * FROM raw
QUALIFY row_number() OVER (PARTITION BY order_id ORDER BY (source_system = 'app') DESC) = 1;
CREATE OR REPLACE TABLE clean AS
SELECT order_id, regexp_replace(order_id, '-R$', '') AS base_id, customer_id, store_id, status,
  CASE lower(trim(city)) WHEN 'bombay' THEN 'Mumbai' WHEN 'mumbai' THEN 'Mumbai'
       WHEN 'bangalore' THEN 'Bengaluru' WHEN 'blr' THEN 'Bengaluru' WHEN 'bengaluru' THEN 'Bengaluru'
       WHEN 'gurgaon' THEN 'Gurugram' WHEN 'gurugram' THEN 'Gurugram'
       WHEN 'hyd' THEN 'Hyderabad' WHEN 'hyderabad' THEN 'Hyderabad' END AS city,
  CASE WHEN created_at LIKE '%Z'
       THEN strptime(created_at, '%Y-%m-%dT%H:%M:%SZ') + INTERVAL 330 MINUTE
       ELSE strptime(created_at, '%Y-%m-%d %H:%M:%S') END AS ts,
  CAST(gmv AS DECIMAL(12,2)) AS gmv, CAST(discount AS DECIMAL(12,2)) AS discount,
  CAST(delivery_fee AS DECIMAL(12,2)) AS fee,
  TRY_CAST(promised_minutes AS DOUBLE) AS promised, TRY_CAST(delivered_minutes AS DOUBLE) AS actual
FROM dedup WHERE lower(is_test) = 'false';
-- o: delivered orders, with any refund attached and night/day taken from the original order
CREATE OR REPLACE TABLE o AS
WITH r AS (SELECT base_id, -sum(gmv) AS refund FROM clean WHERE status = 'REFUNDED' GROUP BY 1)
SELECT c.*, coalesce(r.refund, 0) AS refund, hour(c.ts) AS hr,
  CASE WHEN hour(c.ts) < 4 THEN 'night' ELSE 'day' END AS part,
  c.ts >= TIMESTAMP '2026-09-28' AS launched
FROM clean c LEFT JOIN r USING (base_id) WHERE c.status = 'DELIVERED';
CREATE OR REPLACE TABLE rider AS SELECT CAST(hour AS INT) AS hr, CAST(rider_cost_per_order AS DOUBLE) AS rc FROM read_csv('cost_rider_by_hour.csv', header=true);
CREATE OR REPLACE TABLE stores AS SELECT * FROM read_csv('stores.csv', header=true);
CREATE OR REPLACE TABLE exp AS SELECT * FROM read_csv('experiment_assignment.csv', header=true);
```

### Q1. How many delivered orders are there after cleaning (all 16 weeks)?

**Answer:** 316,981 delivered orders.

```sql
SELECT count(*) AS delivered_orders FROM o;
```

### Q2. What is the net GMV (GMV minus refunds) by city since launch? Rank the cities.

**Answer:** 1. Bengaluru ₹32,123,772; 2. Mumbai ₹29,164,027; 3. Gurugram ₹17,017,373; 4. Hyderabad ₹16,815,853.

```sql
SELECT city, round(sum(gmv),0) AS gmv, round(sum(refund),0) AS refunds, round(sum(gmv - refund),0) AS net_gmv
FROM o WHERE launched GROUP BY city ORDER BY net_gmv DESC;
```

### Q3. What share of orders since launch are night orders (%)?

**Answer:** 16.89% (29,343 of 173,726 orders).

```sql
SELECT count(*) FILTER (part='night') AS night, count(*) AS total,
  round(100.0 * count(*) FILTER (part='night') / count(*), 2) AS night_pct FROM o WHERE launched;
```

### Q4. What is the average order value (GMV) of night orders and of day orders since launch?

**Answer:** Night ₹475.08; day ₹575.30.

```sql
SELECT part, round(avg(gmv),2) AS aov FROM o WHERE launched GROUP BY part ORDER BY part DESC;
```

### Q5. What is the on-time % (delivered within the promised minutes) for night and for day orders since launch?

**Answer:** Night 80.31%; day 66.58%.

```sql
SELECT part, round(100 * avg((actual <= promised)::INT), 2) AS on_time_pct, count(*) - count(actual) AS missing FROM o WHERE launched GROUP BY part ORDER BY part DESC;
```

### Q6. What is the contribution margin per order for night and for day orders since launch (net revenue after discounts, minus rider cost, packaging and night store cost, including store-nights with no orders)?

**Answer:** Night −₹21.52; day ₹97.17. Refunds are not deducted, following the cost sheet (if deducted: night −₹34.44, day ₹86.76).

```sql
WITH storecost AS (  -- every enabled store, every night since launch
  SELECT city, count(*) * 2300.0 * (SELECT date_diff('day', DATE '2026-09-28', max(ts)::DATE) + 1 FROM o) AS cost
  FROM stores WHERE night_enabled GROUP BY city),
m AS (SELECT o.city, part, count(*) AS n,
  sum(0.22 * (gmv - discount)::DOUBLE + fee::DOUBLE - rc - 7) AS before_store,
  sum(refund)::DOUBLE AS refunds
  FROM o JOIN rider USING (hr) WHERE launched GROUP BY o.city, part)
SELECT part,
  round((sum(before_store) - CASE WHEN part='night' THEN (SELECT sum(cost) FROM storecost) ELSE 0 END) / sum(n), 2) AS cm_per_order,
  round((sum(before_store) - sum(refunds) - CASE WHEN part='night' THEN (SELECT sum(cost) FROM storecost) ELSE 0 END) / sum(n), 2) AS cm_if_refunds_deducted
FROM m GROUP BY part ORDER BY part DESC;
```

### Q7. Which city has the most negative contribution margin per night order?

**Answer:** Hyderabad, −₹52.14 per night order (Gurugram −₹50.65, Mumbai −₹9.41, Bengaluru −₹1.77).

```sql
WITH storecost AS (  -- every enabled store, every night since launch
  SELECT city, count(*) * 2300.0 * (SELECT date_diff('day', DATE '2026-09-28', max(ts)::DATE) + 1 FROM o) AS cost
  FROM stores WHERE night_enabled GROUP BY city),
m AS (SELECT o.city, part, count(*) AS n,
  sum(0.22 * (gmv - discount)::DOUBLE + fee::DOUBLE - rc - 7) AS before_store,
  sum(refund)::DOUBLE AS refunds
  FROM o JOIN rider USING (hr) WHERE launched GROUP BY o.city, part)
SELECT city, n, round((before_store - cost) / n, 2) AS night_cm,
  round((before_store - refunds - cost) / n, 2) AS if_refunds_deducted
FROM m JOIN storecost USING (city) WHERE part='night' ORDER BY night_cm;
```

### Q8. What is the night repeat rate: of customers with at least one night order since launch, what % placed 2 or more?

**Answer:** 85.72% (7,687 of 8,968 night customers).

```sql
WITH c AS (SELECT customer_id, count(*) AS n FROM o WHERE launched AND part='night' GROUP BY 1)
SELECT count(*) FILTER (n >= 2) AS repeaters, count(*) AS night_customers,
  round(100.0 * count(*) FILTER (n >= 2) / count(*), 2) AS repeat_pct FROM c;
```

### Q9. What is the refund rate (refunded GMV as % of GMV) for night and for day orders since launch?

**Answer:** Night 2.72%; day 1.81%.

```sql
SELECT part, round(sum(refund),0) AS refunded, round(sum(gmv),0) AS gmv,
  round(100.0 * sum(refund) / sum(gmv), 2) AS refund_pct FROM o WHERE launched GROUP BY part ORDER BY part DESC;
```

### Q10. How many duplicate order rows did you remove?

**Answer:** 3,702 duplicate rows.

```sql
SELECT (SELECT count(*) FROM raw) - (SELECT count(*) FROM dedup) AS duplicate_rows_removed;
```

### Q11. How many raw rows have timestamps stamped in UTC?

**Answer:** 102,224 raw rows (all from legacy_pos).

```sql
SELECT count(*) AS utc_rows FROM raw WHERE created_at LIKE '%Z';
```

### Q12. Experiment: how many night orders per assigned user did the free-delivery group and the control group place since launch, and what is the % lift?

**Answer:** Free delivery 0.7467 (15,754 / 21,098); control 0.6501 (13,589 / 20,902); lift 14.85%.

```sql
WITH n AS (SELECT customer_id, count(*) AS k FROM o WHERE launched AND part='night' GROUP BY 1),
g AS (SELECT experiment_group, count(*) AS users, sum(coalesce(k,0)) AS night_orders,
        sum(coalesce(k,0)) * 1.0 / count(*) AS per_user
      FROM exp LEFT JOIN n USING (customer_id) GROUP BY 1)
SELECT *, round(100 * (per_user / (SELECT per_user FROM g WHERE experiment_group='control') - 1), 2) AS lift_pct
FROM g ORDER BY experiment_group DESC;
```
