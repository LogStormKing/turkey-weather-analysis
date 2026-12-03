-- Q5: Days with max >= 35 C per city: 1973-1982 vs 2013-2022.
-- A year counts only if all hot-season months (May-Sep) have a value,
-- and a city is used only if it has >= 40 such years in 1973-2022.

WITH city_year AS (
    SELECT
        city_name,
        year,
        SUM(hot_days) AS hot_days
    FROM monthly
    WHERE year BETWEEN 1973 AND 2022
      AND month BETWEEN 5 AND 9
    GROUP BY city_name, year
    HAVING COUNT(hot_days) = 5
),
eligible AS (
    SELECT city_name
    FROM city_year
    GROUP BY city_name
    HAVING COUNT(*) >= 40
)
SELECT
    city_name,
    -- CASE inside AVG: only the years of one period are averaged (others are NULL).
    ROUND(AVG(CASE WHEN year BETWEEN 1973 AND 1982 THEN hot_days END), 1) AS first_decade,
    ROUND(AVG(CASE WHEN year BETWEEN 2013 AND 2022 THEN hot_days END), 1) AS last_decade,
    ROUND(
        AVG(CASE WHEN year BETWEEN 2013 AND 2022 THEN hot_days END)
      - AVG(CASE WHEN year BETWEEN 1973 AND 1982 THEN hot_days END), 1
    ) AS difference
FROM city_year
WHERE city_name IN (SELECT city_name FROM eligible)
GROUP BY city_name
ORDER BY difference DESC;
