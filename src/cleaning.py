"""Reusable cleaning functions for the Turkey weather dataset.

Every function takes a DataFrame and returns a NEW DataFrame (the input is never
modified in place). This makes the steps easy to chain with ``DataFrame.pipe`` and
easy to test one by one.
"""
from pathlib import Path

import numpy as np
import pandas as pd

TEMP_COLS = ["avg_temp_c", "min_temp_c", "max_temp_c"]
CORE_COLS = TEMP_COLS + ["precipitation_mm"]

# City names in the source that differ from the official Turkish province names.
CITY_NAME_FIXES = {
    "Antioch on the Orontes": "Hatay",  # historical English name of Antakya (Hatay)
    "Elâzığ": "Elazığ",                 # official spelling has no circumflex
}


# --------------------------------------------------------------------------- #
# Loading
# --------------------------------------------------------------------------- #
def load_turkish_stations(raw_dir: Path) -> pd.DataFrame:
    """Return station metadata (id, name, coordinates) for Turkey only."""
    cities = pd.read_csv(Path(raw_dir) / "cities.csv", dtype={"station_id": str})
    # Filter on the ISO code: a text match on "Turk" would also return Turkmenistan.
    stations = cities.loc[
        cities["iso2"] == "TR", ["station_id", "city_name", "latitude", "longitude"]
    ]
    stations = stations.assign(city_name=stations["city_name"].replace(CITY_NAME_FIXES))
    return stations.reset_index(drop=True)


def load_daily_weather(raw_dir: Path, station_ids: list[str]) -> pd.DataFrame:
    """Read only the given stations from the (large, worldwide) parquet file."""
    df = pd.read_parquet(
        Path(raw_dir) / "daily_weather.parquet",
        filters=[("station_id", "in", list(station_ids))],
    )
    # The stored index restarts for every station, so labels are NOT unique.
    # Label-based operations (.loc, groupby().transform) need a unique index.
    return df.reset_index(drop=True)


# --------------------------------------------------------------------------- #
# Cleaning steps
# --------------------------------------------------------------------------- #
def fix_dtypes(df: pd.DataFrame) -> pd.DataFrame:
    """Use plain strings for ids/names and make sure `date` is a datetime."""
    return df.assign(
        # Categories carry the full worldwide category list (1,245 cities);
        # plain strings avoid empty groups in later groupby calls.
        station_id=df["station_id"].astype(str),
        city_name=df["city_name"].astype(str),
        season=df["season"].astype(str),
        date=pd.to_datetime(df["date"]),
    )


def fix_city_names(df: pd.DataFrame, mapping: dict = CITY_NAME_FIXES) -> pd.DataFrame:
    """Replace non-standard city names with official Turkish names."""
    return df.assign(city_name=df["city_name"].replace(mapping))


def drop_sparse_columns(df: pd.DataFrame, max_missing: float = 0.8) -> pd.DataFrame:
    """Drop columns whose share of missing values is above `max_missing`.

    A column that is mostly empty (e.g. sunshine, wind gusts) cannot support
    any reliable conclusion, and filling it would mean inventing data.
    """
    missing_share = df.isna().mean()
    to_drop = missing_share[missing_share > max_missing].index.tolist()
    return df.drop(columns=to_drop)


def keep_full_years(df: pd.DataFrame, last_year: int = 2022) -> pd.DataFrame:
    """Drop years after `last_year`.

    The source ends in Aug/Sep 2023, so 2023 has no autumn or winter. Keeping it
    would bias every yearly average upwards.
    """
    return df[df["date"].dt.year <= last_year].reset_index(drop=True)


def fix_inconsistent_temperatures(df: pd.DataFrame) -> pd.DataFrame:
    """Set physically impossible temperature combinations to NaN.

    1. min > max: impossible. The values look swapped, but we cannot prove which
       one is wrong, so both are set to NaN instead of guessing.
    2. avg outside [min, max]: impossible as well; we cannot tell which of the
       three values is wrong, so all three are set to NaN for that row.
    Comparisons with NaN return False, so rows with missing values are untouched.
    """
    df = df.copy()
    min_above_max = df["min_temp_c"] > df["max_temp_c"]
    df.loc[min_above_max, ["min_temp_c", "max_temp_c"]] = np.nan

    avg_outside = (df["avg_temp_c"] < df["min_temp_c"]) | (
        df["avg_temp_c"] > df["max_temp_c"]
    )
    df.loc[avg_outside, TEMP_COLS] = np.nan
    return df


def remove_temperature_outliers(
    df: pd.DataFrame, cols: list[str] = TEMP_COLS, z_threshold: float = 5.0
) -> pd.DataFrame:
    """Set temperatures more than `z_threshold` std away from normal to NaN.

    "Normal" is the mean of the same city in the same calendar month, because
    35 °C is ordinary in Antalya in July but impossible in Kars in January.
    A high threshold (5) is used on purpose: real heat waves and cold spells
    should stay in the data; only clear measurement errors should go.
    """
    df = df.copy()
    month = df["date"].dt.month
    for col in cols:
        grouped = df.groupby(["city_name", month])[col]
        # transform() returns one value per ORIGINAL row (the group statistic
        # repeated), so the result lines up with df and can be used directly.
        z = (df[col] - grouped.transform("mean")) / grouped.transform("std")
        df.loc[z.abs() > z_threshold, col] = np.nan
    return df


def add_date_parts(df: pd.DataFrame) -> pd.DataFrame:
    """Add year and month columns used by most analyses."""
    return df.assign(year=df["date"].dt.year, month=df["date"].dt.month)


def clean_weather(raw: pd.DataFrame, last_year: int = 2022) -> pd.DataFrame:
    """Full cleaning pipeline: raw daily rows -> clean daily rows.

    .pipe(f, ...) calls f(df, ...), so the steps read top-to-bottom in order.
    """
    return (
        raw.pipe(fix_dtypes)
        .pipe(fix_city_names)
        .pipe(drop_sparse_columns)
        .pipe(keep_full_years, last_year=last_year)
        .pipe(fix_inconsistent_temperatures)
        .pipe(remove_temperature_outliers)
        .pipe(add_date_parts)
        .sort_values(["city_name", "date"])
        .reset_index(drop=True)
    )


# --------------------------------------------------------------------------- #
# Aggregation
# --------------------------------------------------------------------------- #
def to_monthly(
    daily: pd.DataFrame,
    min_days: int = 20,
    min_days_counts: int = 15,
    hot_day_c: float = 35.0,
    frost_day_c: float = 0.0,
) -> pd.DataFrame:
    """Aggregate clean daily rows to one row per city and month.

    Missing days are NOT filled in. Instead, a monthly mean or total is kept only
    if at least `min_days` valid daily values exist for it; otherwise it is NaN.
    This avoids, for example, a monthly rainfall total that looks low only
    because half of the days were not recorded.

    Hot/frost day counts are estimated from the measured days when at least
    `min_days_counts` days were measured (see the comment below).
    """
    df = daily.assign(
        # Boolean -> float so that missing max/min stays NaN (not counted as False).
        hot_day=(daily["max_temp_c"] >= hot_day_c)
        .astype(float)
        .where(daily["max_temp_c"].notna()),
        frost_day=(daily["min_temp_c"] < frost_day_c)
        .astype(float)
        .where(daily["min_temp_c"].notna()),
    )

    # Named aggregation: new_column=(source_column, function).
    monthly = df.groupby(["city_name", "year", "month"], as_index=False).agg(
        avg_temp_c=("avg_temp_c", "mean"),
        min_temp_c=("min_temp_c", "mean"),
        max_temp_c=("max_temp_c", "mean"),
        precipitation_mm=("precipitation_mm", "sum"),
        hot_days=("hot_day", "sum"),
        frost_days=("frost_day", "sum"),
        n_avg=("avg_temp_c", "count"),
        n_min=("min_temp_c", "count"),
        n_max=("max_temp_c", "count"),
        n_precip=("precipitation_mm", "count"),
    )

    # Averages and totals: only trusted if their own column had enough days.
    rules = {
        "avg_temp_c": "n_avg",
        "min_temp_c": "n_min",
        "max_temp_c": "n_max",
        "precipitation_mm": "n_precip",
    }
    for value_col, count_col in rules.items():
        # mask(cond) replaces values with NaN where cond is True.
        monthly[value_col] = monthly[value_col].mask(monthly[count_col] < min_days)

    # Day counts: scaled from the measured days to the full month.
    # Daily min/max are missing on scattered days (typically 4-7 per month before
    # 2005), so requiring 20 days would discard most years. Instead, the share of
    # hot/frost days among the measured days is multiplied by the month length,
    # e.g. 6 frost days out of 24 measured days in January -> 6/24*31 = 7.75.
    # This assumes missing days are similar to measured days of the same month.
    days_in_month = pd.to_datetime(
        monthly[["year", "month"]].assign(day=1)
    ).dt.days_in_month
    for value_col, count_col in {"hot_days": "n_max", "frost_days": "n_min"}.items():
        scaled = monthly[value_col] / monthly[count_col] * days_in_month
        monthly[value_col] = scaled.where(monthly[count_col] >= min_days_counts)

    return monthly.round(2)
