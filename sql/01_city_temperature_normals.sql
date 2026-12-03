-- Q2: Warmest and coldest cities (1991-2020 climate normal), with station latitude.
-- Same rules as the notebook: a city-month normal needs >= 20 valid years,
-- and a city is only ranked if all 12 monthly normals exist.

WITH city_month AS (
    SELECT
        city_name,
        month,
        AVG(avg_temp_c) AS normal_c          -- AVG ignores NULL, like pandas mean()
    FROM monthly
    WHERE year BETWEEN 1991 AND 2020
    GROUP BY city_name, month
    HAVING COUNT(avg_temp_c) >= 20           -- HAVING filters groups, WHERE filters rows
),
city AS (
    SELECT
        city_name,
        AVG(normal_c) AS annual_mean_c
    FROM city_month
    GROUP BY city_name
    HAVING COUNT(*) = 12
)
SELECT
    c.city_name,
    ROUND(c.annual_mean_c, 1) AS annual_mean_c,
    ROUND(s.latitude, 2)      AS latitude
FROM city AS c
JOIN stations AS s
    ON s.city_name = c.city_name
ORDER BY c.annual_mean_c DESC;
