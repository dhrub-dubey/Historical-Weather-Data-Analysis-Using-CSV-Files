"""
cleaner.py
Cleaning and preprocessing of the raw weather table.

Steps (in this order):
  1. trim city names, parse dates (bad dates -> row removed)
  2. convert numeric columns (non-numbers -> NaN)
  3. range check using config limits (out of range -> NaN)
  4. consistency check: temp_min must not be above temp_max
  5. remove duplicate (city, date) rows
  6. fill short gaps by linear interpolation, per city
  7. rebuild temp_mean from max/min where it is still missing

A dictionary 'log' counts what happened at each step, so the user can see
how much of the data was changed.
"""

import numpy as np
import pandas as pd

NUMERIC_COLS = ["temp_max", "temp_min", "temp_mean", "precipitation",
                "humidity", "wind_speed_max"]

# precipitation is NOT interpolated: a missing rain value cannot be guessed
# from neighbouring days (rain is not smooth like temperature)
INTERPOLATE_COLS = ["temp_max", "temp_min", "temp_mean", "humidity", "wind_speed_max"]


def clean_data(raw, valid_ranges, max_gap=7):
    df = raw.copy()
    log = {"rows_read": len(df)}

    # --- 1. city and date ---
    df["city"] = df["city"].fillna("").astype(str).str.strip().str.title()
    empty_city = df["city"] == ""
    df["date"] = pd.to_datetime(df["date"], format="%Y-%m-%d", errors="coerce")
    bad_rows = df["date"].isna() | empty_city
    log["invalid_date_or_city_removed"] = int(bad_rows.sum())
    df = df[~bad_rows].copy()

    # --- 2. numeric conversion ---
    non_numeric = 0
    for col in NUMERIC_COLS:
        before_na = df[col].isna().sum()
        df[col] = pd.to_numeric(df[col], errors="coerce")
        non_numeric += int(df[col].isna().sum() - before_na)
    log["non_numeric_values"] = non_numeric

    # count blanks that were already in the file (after conversion all
    # missing values are NaN, so subtract the non-numeric ones)
    log["missing_values_in_file"] = int(df[NUMERIC_COLS].isna().sum().sum()) - non_numeric

    # --- 3. range check ---
    out_of_range = 0
    for col, (low, high) in valid_ranges.items():
        if col not in df.columns:
            continue
        mask = (df[col] < low) | (df[col] > high)
        out_of_range += int(mask.sum())
        df.loc[mask, col] = np.nan
    log["out_of_range_values"] = out_of_range

    # --- 4. min > max is physically impossible ---
    wrong = df["temp_min"] > df["temp_max"]
    log["min_greater_than_max"] = int(wrong.sum())
    df.loc[wrong, ["temp_min", "temp_max"]] = np.nan

    # --- 5. duplicates ---
    dup = df.duplicated(subset=["city", "date"], keep="first")
    log["duplicates_removed"] = int(dup.sum())
    df = df[~dup]

    df = df.sort_values(["city", "date"]).reset_index(drop=True)

    # --- 6. fill short gaps, separately for each city ---
    missing_before = int(df[INTERPOLATE_COLS].isna().sum().sum())
    parts = []
    for city, group in df.groupby("city", sort=False):
        g = group.set_index("date")
        g[INTERPOLATE_COLS] = g[INTERPOLATE_COLS].interpolate(
            method="time", limit=max_gap, limit_area="inside")
        parts.append(g.reset_index())
    df = pd.concat(parts, ignore_index=True)
    missing_after = int(df[INTERPOLATE_COLS].isna().sum().sum())
    log["values_interpolated"] = missing_before - missing_after

    # --- 7. mean temperature from max and min ---
    need_mean = df["temp_mean"].isna() & df["temp_max"].notna() & df["temp_min"].notna()
    df.loc[need_mean, "temp_mean"] = (df.loc[need_mean, "temp_max"] + df.loc[need_mean, "temp_min"]) / 2
    log["temp_mean_rebuilt"] = int(need_mean.sum())

    log["missing_values_left"] = int(df[NUMERIC_COLS].isna().sum().sum())
    log["rows_after_cleaning"] = len(df)
    df = df[["date", "city"] + NUMERIC_COLS]
    return df, log


def cleaning_log_lines(log):
    """Readable lines for printing / saving the cleaning log."""
    names = {
        "rows_read": "Rows read from file",
        "invalid_date_or_city_removed": "Rows removed (bad date / empty city)",
        "non_numeric_values": "Non-numeric values found",
        "missing_values_in_file": "Blank values in file",
        "out_of_range_values": "Out-of-range values set to missing",
        "min_greater_than_max": "Rows with min temp > max temp",
        "duplicates_removed": "Duplicate rows removed",
        "values_interpolated": "Values filled by interpolation",
        "temp_mean_rebuilt": "Mean temp rebuilt from max/min",
        "missing_values_left": "Missing values still left",
        "rows_after_cleaning": "Rows after cleaning",
    }
    return [f"{names.get(k, k):<40}: {v}" for k, v in log.items()]
