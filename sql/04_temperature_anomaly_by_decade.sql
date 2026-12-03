-- Q1: Mean temperature anomaly, first vs last decade of 1973-2022.
-- A year counts only if all 12 months are valid; a city is used only if it has
-- >= 45 such years. Each city is compared with its own long-term mean.

WITH city_year AS (
    SELECT
        city_name,
        year,
        AVG(avg_temp_c) AS temp_c
    FROM monthly
    WHERE year BETWEEN 1973 AND 2022
    GROUP BY city_name, year
    HAVING COUNT(avg_temp_c) = 12
),
eligible AS (
    SELECT city_name
    FROM city_year
    GROUP BY city_name
    HAVING COUNT(*) >= 45
),
anomaly AS (
    SELECT
        year,
        -- AVG(...) OVER (PARTITION BY city_name) = each city's own mean on every
        -- row of that city. This is the SQL equivalent of groupby().transform("mean").
        temp_c - AVG(temp_c) OVER (PARTITION BY city_name) AS anomaly_c
    FROM city_year
    WHERE city_name IN (SELECT city_name FROM eligible)
),
yearly AS (
    SELECT year, AVG(anomaly_c) AS anomaly_c
    FROM anomaly
    GROUP BY year
)
SELECT
    CASE WHEN year <= 1982 THEN '1973-1982' ELSE '2013-2022' END AS period,
    ROUND(AVG(anomaly_c), 2) AS mean_anomaly_c
FROM yearly
WHERE year BETWEEN 1973 AND 1982
   OR year BETWEEN 2013 AND 2022
GROUP BY period
ORDER BY period;
