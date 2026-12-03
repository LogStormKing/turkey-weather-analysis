-- Q4: In which months does precipitation fall? (1991-2020 normal, average over cities)
-- Only cities with a valid normal for all 12 months are used.

WITH city_month AS (
    SELECT
        city_name,
        month,
        AVG(precipitation_mm) AS normal_mm
    FROM monthly
    WHERE year BETWEEN 1991 AND 2020
    GROUP BY city_name, month
    HAVING COUNT(precipitation_mm) >= 20
),
full_cities AS (
    SELECT city_name
    FROM city_month
    GROUP BY city_name
    HAVING COUNT(*) = 12
),
turkey_month AS (
    SELECT
        month,
        AVG(normal_mm) AS mm
    FROM city_month
    WHERE city_name IN (SELECT city_name FROM full_cities)
    GROUP BY month
)
SELECT
    month,
    ROUND(mm, 1) AS mm,
    -- Window function: SUM(mm) OVER () is the total of ALL rows,
    -- shown next to every row without collapsing them like GROUP BY would.
    ROUND(100.0 * mm / SUM(mm) OVER (), 1) AS pct_of_year
FROM turkey_month
ORDER BY month;
