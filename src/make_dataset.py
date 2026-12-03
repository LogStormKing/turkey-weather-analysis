"""Build the processed dataset from the raw Kaggle files.

Run from the project root:
    python -m src.make_dataset
"""
from pathlib import Path

from src.cleaning import clean_weather, load_daily_weather, load_turkish_stations, to_monthly
from src.database import write_tables

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"


def main() -> None:
    stations = load_turkish_stations(RAW_DIR)
    raw = load_daily_weather(RAW_DIR, stations["station_id"].tolist())
    daily = clean_weather(raw)
    monthly = to_monthly(daily)

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    stations.to_csv(PROCESSED_DIR / "stations.csv", index=False)
    daily.to_parquet(PROCESSED_DIR / "turkey_weather_daily.parquet", index=False)
    monthly.to_csv(PROCESSED_DIR / "turkey_weather_monthly.csv", index=False)
    # SQLite copy for the SQL queries in sql/ (not committed, rebuilt here).
    write_tables(PROCESSED_DIR / "weather.db", {"stations": stations, "monthly": monthly})

    print(f"raw rows:     {len(raw):>9,}")
    print(f"daily rows:   {len(daily):>9,}")
    print(f"monthly rows: {len(monthly):>9,}")
    print(f"saved to:     {PROCESSED_DIR}")


if __name__ == "__main__":
    main()
