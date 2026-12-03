# Turkey Weather Analysis

An end-to-end data analysis of **daily weather observations from 44 Turkish weather
stations**: loading a large raw file, cleaning real-world messy data, answering six
questions with charts, and cross-checking the results with SQL.

![Annual temperature anomaly](figures/01_temperature_anomaly.png)

## Key Findings

| # | Question | Finding |
|---|---|---|
| 1 | Has the annual mean temperature changed? | **+0.42 °C per decade** (1973–2022, 19 cities). 2013–2022 was **1.5 °C warmer** than 1973–1982; 18 of 19 cities warmed. |
| 2 | Warmest and coldest cities? | Hatay (21.0 °C) is the warmest and Kars (5.3 °C) the coldest (1991–2020 normal). |
| 3 | How does the yearly cycle differ? | July–January difference ranges from 16.5 °C (Samsun, Hatay) to 30.0 °C (Bingöl). |
| 4 | Where and when does it rain? | From 376 mm/year (Erzincan) to 1,207 mm/year (Zonguldak). Dec–Feb brings 37.5 % of the yearly total, Jun–Aug only 11.2 %. |
| 5 | Very hot days (max ≥ 35 °C)? | Rose from **13.1 to 20.4 days per city** (1973–1982 vs 2013–2022), mostly driven by a few cities. |
| 6 | Frost days (min < 0 °C)? | Fell from **66.7 to 61.7 days per city**: a smaller and less uniform change than for hot days. |

Each finding is computed from the data in the notebook, and four of them are
reproduced independently with SQL (see [SQL cross-check](#sql-cross-check)).

## Data

- **Source:** [The Weather Dataset](https://www.kaggle.com/datasets/guillemservera/global-daily-climate-data) on Kaggle
  (daily observations for ~1,250 cities worldwide). See the Kaggle page for the original data sources and licence.
- **Files used:** `daily_weather.parquet` (~244 MB, 27.6 million rows) and `cities.csv` (station metadata).
- **Subset:** the 44 stations in Turkey → 752,733 daily rows.
- Raw files are **not** included in this repository (see [How to Run](#how-to-run)).

## Tools

| Purpose | Tools |
|---|---|
| Data handling | Python 3.13, pandas, NumPy, PyArrow (parquet) |
| Visualisation | Matplotlib, Seaborn |
| Database & queries | SQLite (`sqlite3`), SQL |
| Environment | Jupyter Notebook, venv |

## Project Structure

```
.
├── data/
│   ├── raw/                  # Kaggle files (not committed)
│   └── processed/            # Clean data produced by the pipeline
│       ├── stations.csv
│       ├── turkey_weather_daily.parquet
│       └── turkey_weather_monthly.csv
├── notebooks/
│   └── turkey_weather_analysis.ipynb   # Full step-by-step analysis
├── src/
│   ├── cleaning.py           # Reusable loading / cleaning / aggregation functions
│   ├── database.py           # SQLite helpers
│   └── make_dataset.py       # One-command pipeline: raw -> processed + SQLite
├── sql/                      # The four SQL queries used in the cross-check
├── figures/                  # Charts exported from the notebook
├── requirements.txt
└── README.md
```

## Data Cleaning

The raw data had several real-world problems. Each step is a small function in
[`src/cleaning.py`](src/cleaning.py) and is applied and measured one by one in the notebook.

| Problem found | Decision | Why |
|---|---|---|
| Filtering by country name `"Turk"` also matched Turkmenistan | Filter by ISO code `TR` | Exact match |
| The parquet index restarts for every station (duplicate labels) | Reset the index | Label-based operations need unique labels |
| Non-standard names (`Antioch on the Orontes`, `Elâzığ`) | Renamed to `Hatay`, `Elazığ` | Official province names |
| 6 columns are 82–100 % empty (wind, pressure, snow, sunshine) | Dropped | Filling them would mean inventing data |
| 2023 ends in August/September | Kept years ≤ 2022 | A year without winter would look too warm |
| 3,131 rows with `min > max` | Both values set to NaN | They look swapped, but which one is wrong cannot be proven |
| 1,351 rows with `avg` outside `[min, max]` | All three set to NaN | Impossible combination |
| 99 temperatures > 5 std from the same city's monthly mean | Set to NaN | Clear measurement errors; the high threshold keeps real heat waves and cold spells |
| 92 days with > 150 mm precipitation | **Kept** | Rare but plausible; they appear inside multi-day rain events |

**Missing days are never filled in.** Data is aggregated to months, and a monthly
mean or total is only kept if at least 20 days were measured. Hot/frost day counts
use the share among measured days scaled to the full month (requires ≥ 15 measured days),
because daily min/max values are missing on scattered days in most older records.

Result: 742,063 clean daily rows and 24,936 city-month rows.

## Results

### 1. Temperature trend
Each city is compared with its own long-term mean (anomaly), so that cities missing
in some years do not distort the average.

![Temperature anomaly](figures/01_temperature_anomaly.png)

### 2. Warmest and coldest cities
![Mean annual temperature by city](figures/02_city_mean_temperature.png)

### 3. Yearly temperature cycle
![Monthly temperature heatmap](figures/03_monthly_temperature_heatmap.png)

### 4. Precipitation
![Precipitation](figures/04_precipitation.png)

### 5. Very hot days
The increase is concentrated in a few cities: Elazığ (+28 days), Muğla (+27), Edirne (+19).
Antalya stayed roughly flat at about 40 days.

![Hot days](figures/05_hot_days.png)

### 6. Frost days
15 of 20 cities have fewer frost days, but Uşak (+39) and Erzincan (+12) have more.
Uşak's jump is large enough that it should be checked against another source.

![Frost days](figures/06_frost_days.png)

## SQL Cross-Check

The clean monthly table and the station table are loaded into SQLite, and four
findings are reproduced with SQL. Every result is compared automatically with the
pandas result in the notebook, and all four match.

| Query | Reproduces | SQL concepts |
|---|---|---|
| [`01_city_temperature_normals.sql`](sql/01_city_temperature_normals.sql) | Finding 2 | CTE, `GROUP BY`, `HAVING`, `JOIN` |
| [`02_monthly_precipitation_share.sql`](sql/02_monthly_precipitation_share.sql) | Finding 4 | Window function `SUM() OVER ()` |
| [`03_hot_days_by_city.sql`](sql/03_hot_days_by_city.sql) | Finding 5 | Conditional aggregation `AVG(CASE WHEN ...)` |
| [`04_temperature_anomaly_by_decade.sql`](sql/04_temperature_anomaly_by_decade.sql) | Finding 1 | `AVG() OVER (PARTITION BY ...)` |

## Limitations

- **Station coverage:** Istanbul and Adana are not in the dataset, and each finding uses
  only the cities with long enough records (19, 17 or 20 cities for the trends).
- **Single stations:** each city is represented by one station; station moves or
  instrument changes are not documented in the data and cannot be corrected here.
- **Day-count estimate:** hot/frost day counts assume that missing days resemble the
  measured days of the same month.
- **Unexplained outliers:** Sivas cools while the other 18 cities warm, and Uşak's frost
  days rise sharply; these are reported as found, not explained.

## How to Run

Commands are for Windows PowerShell (on macOS/Linux use `source .venv/bin/activate`).

1. Clone the repository and create a virtual environment:
   ```powershell
   git clone https://github.com/LogStormKing/turkey-weather-analysis.git
   cd turkey-weather-analysis
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
2. Download the dataset from [Kaggle](https://www.kaggle.com/datasets/guillemservera/global-daily-climate-data)
   and put `daily_weather.parquet`, `cities.csv` and `countries.csv` into `data/raw/`.
3. Build the processed data and the SQLite database:
   ```powershell
   python -m src.make_dataset
   ```
4. Open the notebook:
   ```powershell
   python -m notebook notebooks/turkey_weather_analysis.ipynb
   ```

The notebook starts from the raw files, so step 2 is required to re-run it. The processed
CSV/parquet files are already in the repository if you only want to explore the clean data.
