-- Step 2: run with   sqlite3 bank.db < 2_query.sql
DROP TABLE IF EXISTS filings;
DROP TABLE IF EXISTS branches;
DROP TABLE IF EXISTS rates;
.mode csv
.import filings.csv filings
.import branches.csv branches
.import rates.csv rates

-- A. Turn year-to-date expense into one quarter's expense
DROP VIEW IF EXISTS quarter_flows;
CREATE VIEW quarter_flows AS
WITH x AS (
  SELECT *,
    LAG(ytd_expense) OVER (PARTITION BY rssd_id, year ORDER BY quarter) AS prev_ytd,
    LAG(quarter)     OVER (PARTITION BY rssd_id, year ORDER BY quarter) AS prev_q
  FROM filings
)
SELECT rssd_id,
  CAST(year AS INT)    AS year,
  CAST(quarter AS INT) AS quarter,
  CASE WHEN quarter+0 = 1 THEN ytd_expense+0
       WHEN quarter - prev_q = 1 THEN ytd_expense - prev_ytd
  END AS expense,                      -- empty if the earlier quarter is missing
  NULLIF(avg_balance+0, 0) AS avg_balance,
  NULLIF(maturing_3m, '') * 1.0 / NULLIF(total_large+0, 0) AS repricing_share,
  CASE quarter+0 WHEN 1 THEN 90 + (year % 4 = 0) WHEN 2 THEN 91 ELSE 92 END AS days
FROM x;

-- B. Each bank's deposits in each county
DROP VIEW IF EXISTS bank_county;
CREATE VIEW bank_county AS
SELECT rssd_id, year+0 AS year, county, SUM(deposits) AS dep
FROM branches GROUP BY rssd_id, year, county;

-- C. How crowded is each bank's market? (near 1 = few banks, near 0 = many)
DROP VIEW IF EXISTS footprint;
CREATE VIEW footprint AS
WITH share AS (
  SELECT *, dep * 1.0 / SUM(dep) OVER (PARTITION BY county, year) AS s
  FROM bank_county
),
county_score AS (
  SELECT county, year, SUM(s * s) AS hhi FROM share GROUP BY county, year
)
SELECT b.rssd_id, b.year, SUM(b.dep * c.hhi) / SUM(b.dep) AS concentration
FROM bank_county b JOIN county_score c USING (county, year)
GROUP BY b.rssd_id, b.year;

-- D. Join everything and rank each bank against similar banks
DROP TABLE IF EXISTS result;
CREATE TABLE result AS
WITH a AS (
  SELECT q.*,
    q.expense * 1.0 / q.avg_balance * 365 / q.days AS cost,
    f.concentration,
    r.effr / 100.0 AS effr,
    r.tbill_3m / 100.0 AS tbill_3m
  FROM quarter_flows q
  -- June data is public later in the year, so Q1 and Q2 use last year's
  LEFT JOIN footprint f ON f.rssd_id = q.rssd_id
       AND f.year = q.year - (q.quarter <= 2)
  LEFT JOIN rates r ON r.year+0 = q.year AND r.quarter+0 = q.quarter
),
g AS (
  SELECT *,
    NTILE(2) OVER (PARTITION BY year, quarter ORDER BY avg_balance)   AS size_group,
    NTILE(2) OVER (PARTITION BY year, quarter ORDER BY concentration) AS market_group
  FROM a
  WHERE cost IS NOT NULL
)
SELECT *,
  PERCENT_RANK() OVER (PARTITION BY year, quarter, size_group, market_group
                       ORDER BY cost) AS peer_rank
FROM g;

.headers on
.output result.csv
SELECT * FROM result ORDER BY rssd_id, year, quarter;
.output stdout
