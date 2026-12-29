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

-- Q1
SELECT count(*) AS delivered_orders FROM o;

-- Q2
SELECT city, round(sum(gmv),0) AS gmv, round(sum(refund),0) AS refunds, round(sum(gmv - refund),0) AS net_gmv
FROM o WHERE launched GROUP BY city ORDER BY net_gmv DESC;

-- Q3
SELECT count(*) FILTER (part='night') AS night, count(*) AS total,
  round(100.0 * count(*) FILTER (part='night') / count(*), 2) AS night_pct FROM o WHERE launched;

-- Q4
SELECT part, round(avg(gmv),2) AS aov FROM o WHERE launched GROUP BY part ORDER BY part DESC;

-- Q5
SELECT part, round(100 * avg((actual <= promised)::INT), 2) AS on_time_pct, count(*) - count(actual) AS missing FROM o WHERE launched GROUP BY part ORDER BY part DESC;

-- Q6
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

-- Q7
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

-- Q8
WITH c AS (SELECT customer_id, count(*) AS n FROM o WHERE launched AND part='night' GROUP BY 1)
SELECT count(*) FILTER (n >= 2) AS repeaters, count(*) AS night_customers,
  round(100.0 * count(*) FILTER (n >= 2) / count(*), 2) AS repeat_pct FROM c;

-- Q9
SELECT part, round(sum(refund),0) AS refunded, round(sum(gmv),0) AS gmv,
  round(100.0 * sum(refund) / sum(gmv), 2) AS refund_pct FROM o WHERE launched GROUP BY part ORDER BY part DESC;

-- Q10
SELECT (SELECT count(*) FROM raw) - (SELECT count(*) FROM dedup) AS duplicate_rows_removed;

-- Q11
SELECT count(*) AS utc_rows FROM raw WHERE created_at LIKE '%Z';

-- Q12
WITH n AS (SELECT customer_id, count(*) AS k FROM o WHERE launched AND part='night' GROUP BY 1),
g AS (SELECT experiment_group, count(*) AS users, sum(coalesce(k,0)) AS night_orders,
        sum(coalesce(k,0)) * 1.0 / count(*) AS per_user
      FROM exp LEFT JOIN n USING (customer_id) GROUP BY 1)
SELECT *, round(100 * (per_user / (SELECT per_user FROM g WHERE experiment_group='control') - 1), 2) AS lift_pct
FROM g ORDER BY experiment_group DESC;
