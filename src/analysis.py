"""
analysis.py
All the computations of the project. Some methods (moving average, linear
regression, Pearson correlation, spell detection, z-score) are written by
hand with NumPy instead of calling a ready-made library function, so that
the working of each method is visible in the code.
"""

import numpy as np
import pandas as pd

MONTH_NAMES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
               "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


# ------------------------------------------------------------------
# Filtering
# ------------------------------------------------------------------
def filter_data(df, city=None, start=None, end=None):
    """Return rows of one city (or all cities if city is None) between
    start and end dates (both inclusive)."""
    out = df
    if city:
        out = out[out["city"] == city]
    if start is not None:
        out = out[out["date"] >= pd.Timestamp(start)]
    if end is not None:
        out = out[out["date"] <= pd.Timestamp(end)]
    return out.reset_index(drop=True)


# ------------------------------------------------------------------
# Descriptive statistics
# ------------------------------------------------------------------
def describe(values):
    """Basic statistics of a 1-D array. NaN values are ignored."""
    arr = np.asarray(values, dtype=float)
    arr = arr[~np.isnan(arr)]
    n = len(arr)
    if n == 0:
        raise ValueError("No valid values to describe.")

    mean = arr.sum() / n
    # sample standard deviation (n - 1); with one value it is 0
    std = np.sqrt(((arr - mean) ** 2).sum() / (n - 1)) if n > 1 else 0.0
    return {
        "count": n,
        "mean": mean,
        "median": float(np.median(arr)),
        "std": float(std),
        "min": float(arr.min()),
        "p10": float(np.percentile(arr, 10)),
        "p90": float(np.percentile(arr, 90)),
        "max": float(arr.max()),
        "range": float(arr.max() - arr.min()),
    }


# ------------------------------------------------------------------
# Aggregation
# ------------------------------------------------------------------
def monthly_summary(df, rainy_threshold=2.5):
    d = df.copy()
    d["year"] = d["date"].dt.year
    d["month"] = d["date"].dt.month
    d["rainy"] = d["precipitation"] >= rainy_threshold
    g = d.groupby(["city", "year", "month"])
    out = g.agg(avg_temp=("temp_mean", "mean"),
                highest_temp=("temp_max", "max"),
                lowest_temp=("temp_min", "min"),
                total_rain_mm=("precipitation", "sum"),
                rainy_days=("rainy", "sum"),
                avg_humidity=("humidity", "mean")).reset_index()
    return out.round(2)


def yearly_summary(df, rainy_threshold=2.5):
    d = df.copy()
    d["year"] = d["date"].dt.year
    d["rainy"] = d["precipitation"] >= rainy_threshold
    out = d.groupby(["city", "year"]).agg(
        days=("date", "count"),
        avg_temp=("temp_mean", "mean"),
        avg_max_temp=("temp_max", "mean"),
        highest_temp=("temp_max", "max"),
        lowest_temp=("temp_min", "min"),
        total_rain_mm=("precipitation", "sum"),
        rainy_days=("rainy", "sum")).reset_index()
    return out.round(2)


def month_year_matrix(df, column="temp_mean"):
    """2-D table (years x 12 months) of the monthly mean of a column.
    Used for the heat-map. Returns (matrix, list_of_years)."""
    d = df.copy()
    d["year"] = d["date"].dt.year
    d["month"] = d["date"].dt.month
    pivot = d.pivot_table(index="year", columns="month", values=column, aggfunc="mean")
    pivot = pivot.reindex(columns=range(1, 13))
    return pivot.to_numpy(), list(pivot.index)


def monthly_climatology(df):
    """Average of each calendar month over all years (Jan..Dec)."""
    d = df.copy()
    d["month"] = d["date"].dt.month
    d["year"] = d["date"].dt.year
    # rain: first total per (year, month), then average over years
    rain = d.groupby(["year", "month"])["precipitation"].sum().groupby("month").mean()
    temp = d.groupby("month")["temp_mean"].mean()
    tmax = d.groupby("month")["temp_max"].mean()
    tmin = d.groupby("month")["temp_min"].mean()
    out = pd.DataFrame({"month": MONTH_NAMES,
                        "avg_temp": temp.reindex(range(1, 13)).values,
                        "avg_max": tmax.reindex(range(1, 13)).values,
                        "avg_min": tmin.reindex(range(1, 13)).values,
                        "avg_rain_mm": rain.reindex(range(1, 13)).values})
    return out.round(2)


# ------------------------------------------------------------------
# Moving average (cumulative sum method)
# ------------------------------------------------------------------
def moving_average(values, window):
    """
    Simple moving average. The first (window-1) results are NaN because a
    full window is not yet available.
    Uses the running-sum trick: sum(x[i-w+1..i]) = c[i+1] - c[i-w+1]
    where c is the cumulative sum with a leading 0.
    """
    if not isinstance(window, (int, np.integer)) or window < 1:
        raise ValueError("Window must be a positive whole number.")
    x = np.asarray(values, dtype=float)
    if window > len(x):
        raise ValueError(f"Window ({window}) is larger than the number of values ({len(x)}).")
    c = np.concatenate(([0.0], np.cumsum(x)))
    result = np.full(len(x), np.nan)
    result[window - 1:] = (c[window:] - c[:-window]) / window
    return result


# ------------------------------------------------------------------
# Linear regression by least squares
# ------------------------------------------------------------------
def linear_trend(x, y):
    """
    Fits y = a + b*x using the least squares formulas
        b = sum((x - xm)(y - ym)) / sum((x - xm)^2)
        a = ym - b*xm
    and R^2 = 1 - SS_res / SS_tot.
    """
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    ok = ~(np.isnan(x) | np.isnan(y))
    x, y = x[ok], y[ok]
    if len(x) < 3:
        raise ValueError("At least 3 points are needed to fit a trend.")
    xm, ym = x.mean(), y.mean()
    sxx = ((x - xm) ** 2).sum()
    if sxx == 0:
        raise ValueError("All x values are the same; trend cannot be computed.")
    b = ((x - xm) * (y - ym)).sum() / sxx
    a = ym - b * xm
    y_pred = a + b * x
    ss_res = ((y - y_pred) ** 2).sum()
    ss_tot = ((y - ym) ** 2).sum()
    r2 = 1 - ss_res / ss_tot if ss_tot > 0 else 0.0
    return {"slope": b, "intercept": a, "r_squared": r2, "n": len(x)}


def temperature_trend(df):
    """Trend of the yearly average temperature. Only full years
    (at least 360 days) are used so that a half year does not bias it."""
    yearly = yearly_summary(df)
    yearly = yearly[yearly["days"] >= 360]
    res = linear_trend(yearly["year"], yearly["avg_temp"])
    res["per_decade"] = res["slope"] * 10
    res["years"] = yearly["year"].tolist()
    res["values"] = yearly["avg_temp"].tolist()
    return res


# ------------------------------------------------------------------
# Spell detection (consecutive days)
# ------------------------------------------------------------------
def find_spells(dates, condition, min_days):
    """
    Scan a boolean list and return every run of True values that is at
    least min_days long. Each spell is (start_index, end_index, length).
    If a calendar day is missing between two rows the run is broken,
    because we cannot say that the missing day met the condition.
    """
    spells = []
    run_start = None
    n = len(condition)
    dates = list(dates)
    one_day = pd.Timedelta(days=1)
    for i in range(n):
        gap = i > 0 and (dates[i] - dates[i - 1]) != one_day
        if gap and run_start is not None:
            length = i - run_start
            if length >= min_days:
                spells.append((run_start, i - 1, length))
            run_start = None
        if condition[i]:
            if run_start is None:
                run_start = i
        else:
            if run_start is not None:
                length = i - run_start
                if length >= min_days:
                    spells.append((run_start, i - 1, length))
                run_start = None
    # a spell may continue up to the last day
    if run_start is not None and n - run_start >= min_days:
        spells.append((run_start, n - 1, n - run_start))
    return spells


def detect_heatwaves(df, threshold=40.0, min_days=3):
    """Heatwave = at least min_days days in a row with temp_max >= threshold."""
    if min_days < 1:
        raise ValueError("Minimum days must be at least 1.")
    rows = []
    for city, g in df.groupby("city"):
        g = g.sort_values("date").reset_index(drop=True)
        cond = (g["temp_max"] >= threshold).to_numpy()
        for s, e, length in find_spells(g["date"], cond, min_days):
            rows.append({"city": city,
                         "start_date": g.loc[s, "date"].date(),
                         "end_date": g.loc[e, "date"].date(),
                         "days": length,
                         "peak_temp": round(g.loc[s:e, "temp_max"].max(), 1)})
    return pd.DataFrame(rows, columns=["city", "start_date", "end_date", "days", "peak_temp"])


def longest_dry_spell(df, dry_threshold=1.0):
    """Longest run of days with rain below dry_threshold, for each city."""
    result = {}
    for city, g in df.groupby("city"):
        g = g.sort_values("date").reset_index(drop=True)
        cond = (g["precipitation"] < dry_threshold).to_numpy()
        spells = find_spells(g["date"], cond, 1)
        if not spells:
            result[city] = None
            continue
        s, e, length = max(spells, key=lambda t: t[2])
        result[city] = {"start": g.loc[s, "date"].date(), "end": g.loc[e, "date"].date(),
                        "days": length}
    return result


def heavy_rain_days(df, threshold=64.5):
    d = df[df["precipitation"] >= threshold]
    return d[["city", "date", "precipitation"]].sort_values(
        "precipitation", ascending=False).reset_index(drop=True)


# ------------------------------------------------------------------
# Anomaly detection (z-score against the same calendar month)
# ------------------------------------------------------------------
def zscore_anomalies(df, column="temp_mean", threshold=2.5):
    """
    A May day is compared with all May days, a Dec day with all Dec days,
    etc. This removes the normal seasonal cycle, so only unusual days are
    flagged:  z = (x - month_mean) / month_std
    """
    if threshold <= 0:
        raise ValueError("Z-score threshold must be greater than 0.")
    d = df[["city", "date", column]].copy()
    d["month"] = d["date"].dt.month
    grp = d.groupby(["city", "month"])[column]
    d["month_mean"] = grp.transform("mean")
    d["month_std"] = grp.transform("std")
    d["z_score"] = (d[column] - d["month_mean"]) / d["month_std"]
    flagged = d[d["z_score"].abs() >= threshold].copy()
    flagged["type"] = np.where(flagged["z_score"] > 0, "Unusually warm", "Unusually cold")
    flagged = flagged[["city", "date", column, "month_mean", "z_score", "type"]]
    return flagged.round(2).reset_index(drop=True), d


# ------------------------------------------------------------------
# Correlation
# ------------------------------------------------------------------
def pearson(x, y):
    """Pearson correlation coefficient r between two arrays."""
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    ok = ~(np.isnan(x) | np.isnan(y))
    x, y = x[ok], y[ok]
    if len(x) < 2:
        raise ValueError("Need at least 2 pairs of values for correlation.")
    dx, dy = x - x.mean(), y - y.mean()
    denom = np.sqrt((dx ** 2).sum() * (dy ** 2).sum())
    if denom == 0:
        return 0.0
    return float((dx * dy).sum() / denom)


def correlation_matrix(df, columns):
    """Builds the k x k correlation matrix using pearson() in a double loop."""
    k = len(columns)
    m = np.zeros((k, k))
    for i in range(k):
        for j in range(k):
            if i == j:
                m[i, j] = 1.0
            elif j < i:
                m[i, j] = m[j, i]          # matrix is symmetric
            else:
                m[i, j] = pearson(df[columns[i]], df[columns[j]])
    return pd.DataFrame(m, index=columns, columns=columns).round(3)


def describe_strength(r):
    a = abs(r)
    if a >= 0.7:
        s = "strong"
    elif a >= 0.4:
        s = "moderate"
    elif a >= 0.2:
        s = "weak"
    else:
        return "almost no"
    return s + (" positive" if r > 0 else " negative")


# ------------------------------------------------------------------
# City comparison
# ------------------------------------------------------------------
def compare_cities(df, rainy_threshold=2.5, heat_threshold=40.0):
    rows = []
    for city, g in df.groupby("city"):
        years = g["date"].dt.year.nunique()
        rows.append({
            "city": city,
            "avg_temp": g["temp_mean"].mean(),
            "avg_max_temp": g["temp_max"].mean(),
            "highest_temp": g["temp_max"].max(),
            "lowest_temp": g["temp_min"].min(),
            "avg_annual_rain_mm": g["precipitation"].sum() / years,
            "rainy_days_per_year": (g["precipitation"] >= rainy_threshold).sum() / years,
            f"days_above_{int(heat_threshold)}C_per_year": (g["temp_max"] >= heat_threshold).sum() / years,
            "avg_humidity": g["humidity"].mean(),
        })
    return pd.DataFrame(rows).round(2)


# ------------------------------------------------------------------
# Interpretation of results in plain sentences
# ------------------------------------------------------------------
def interpret(city, stats_t, trend, heatwaves, clim, dry, corr):
    lines = []
    lines.append(f"Average daily mean temperature in {city} was {stats_t['mean']:.1f} C; "
                 f"daily means ranged from {stats_t['min']:.1f} C to {stats_t['max']:.1f} C.")

    pd_ = trend["per_decade"]
    if abs(pd_) < 0.05:
        lines.append("The yearly average temperature shows no clear trend.")
    else:
        word = "warming" if pd_ > 0 else "cooling"
        lines.append(f"Yearly average temperature shows a {word} trend of "
                     f"{abs(pd_):.2f} C per decade (R^2 = {trend['r_squared']:.2f}).")
        if trend["r_squared"] < 0.3:
            lines.append("R^2 is low, so year-to-year variation is larger than the trend; "
                         "a longer record is needed before calling it a firm trend.")

    hottest = clim.loc[clim["avg_max"].idxmax(), "month"]
    wettest = clim.loc[clim["avg_rain_mm"].idxmax(), "month"]
    lines.append(f"{hottest} has the highest average maximum temperature and {wettest} is the wettest month "
                 f"({clim['avg_rain_mm'].max():.0f} mm in a typical year).")

    if len(heatwaves) == 0:
        lines.append("No heatwave spell was found with the chosen threshold.")
    else:
        longest = heatwaves.loc[heatwaves["days"].idxmax()]
        lines.append(f"{len(heatwaves)} heatwave spell(s) found; the longest lasted "
                     f"{longest['days']} days from {longest['start_date']} (peak {longest['peak_temp']} C).")

    if dry:
        lines.append(f"Longest dry spell: {dry['days']} days ({dry['start']} to {dry['end']}).")

    r = corr.loc["temp_max", "humidity"]
    lines.append(f"Maximum temperature and humidity have {describe_strength(r)} "
                 f"correlation (r = {r:.2f}).")
    return lines
