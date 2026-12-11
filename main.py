"""
main.py  -  Historical Weather Data Analysis Using CSV Files

Entry point of the program. It can run in two ways:

  1) Interactive menu (default)
        python main.py

  2) Automatic full report for one city (no questions asked)
        python main.py --auto --city Kolkata --start 2015-01-01 --end 2024-12-31

Use  python main.py --help  to see all options.
For the graphical window run  python gui.py  instead.
"""

import argparse
import os
import sys

import numpy as np

from src import analysis as an
from src import plots
from src import report
from src.cleaner import clean_data, cleaning_log_lines, NUMERIC_COLS
from src.loader import load_config, load_csv, DataFormatError
from src.validation import (ask, parse_date, parse_int, parse_float,
                            parse_choice, check_date_range)

UNITS = {"temp_max": "C", "temp_min": "C", "temp_mean": "C",
         "precipitation": "mm", "humidity": "%", "wind_speed_max": "km/h"}


class Session:
    """Holds everything the menu options share: config, data and the
    currently selected city / period."""

    def __init__(self, cfg):
        self.cfg = cfg
        self.data = None          # cleaned data of all cities
        self.log = None           # cleaning log
        self.city = None
        self.start = None
        self.end = None

    # the part of the data the user is currently working on
    def selected(self):
        return an.filter_data(self.data, self.city, self.start, self.end)

    def out(self):
        return self.cfg["output_folder"]


def line(char="-", n=60):
    print(char * n)


# ------------------------------------------------------------------
# Menu actions
# ------------------------------------------------------------------
def load_dataset(s, path=None):
    path = path or s.cfg["data_file"]
    print(f"\nLoading {path} ...")
    raw = load_csv(path, s.cfg["required_columns"])
    s.data, s.log = clean_data(raw, s.cfg["valid_ranges"], s.cfg["max_gap_to_fill_days"])
    if len(s.data) == 0:
        raise DataFormatError("No usable rows are left after cleaning.")
    # default selection = first city, full period
    s.city = sorted(s.data["city"].unique())[0]
    s.start = s.data["date"].min().date()
    s.end = s.data["date"].max().date()
    print(f"Loaded {len(s.data)} clean rows. Cities: {', '.join(sorted(s.data['city'].unique()))}")
    print(f"Period: {s.start} to {s.end}")


def show_overview(s):
    line("=")
    print("DATA CLEANING LOG")
    line()
    for ln in cleaning_log_lines(s.log):
        print("  " + ln)
    line()
    print("Rows per city:")
    counts = s.data.groupby("city")["date"].agg(["count", "min", "max"])
    for city, row in counts.iterrows():
        print(f"  {city:<10} {row['count']:>6} rows  {row['min'].date()} to {row['max'].date()}")
    print("\nFirst 5 rows of cleaned data:")
    print(s.data.head().to_string(index=False))


def select_city_period(s):
    cities = sorted(s.data["city"].unique())
    print("Available cities:", ", ".join(cities))
    s.city = ask("City", lambda t: parse_choice(t, cities), default=s.city)
    dmin = s.data["date"].min().date()
    dmax = s.data["date"].max().date()
    while True:
        start = ask("Start date (YYYY-MM-DD)", parse_date, default=dmin)
        end = ask("End date (YYYY-MM-DD)", parse_date, default=dmax)
        try:
            check_date_range(start, end, dmin, dmax)
        except ValueError as e:
            print(f"  Invalid period: {e}")
            continue
        if len(an.filter_data(s.data, s.city, start, end)) == 0:
            print("  No data for this city in that period, try again.")
            continue
        break
    s.start, s.end = start, end
    print(f"Selected: {s.city}, {s.start} to {s.end} ({len(s.selected())} days)")


def descriptive_stats(s, column=None):
    if column is None:
        print("Variables:", ", ".join(NUMERIC_COLS))
        column = ask("Variable", lambda t: parse_choice(t, NUMERIC_COLS), default="temp_max")
    st = an.describe(s.selected()[column])
    print(f"\nStatistics of {column} for {s.city} ({s.start} to {s.end})")
    for ln in report.format_stats(st, UNITS[column]):
        print(ln)
    return st


def monthly_yearly(s):
    d = s.selected()
    th = s.cfg["rainy_day_threshold_mm"]
    yearly = an.yearly_summary(d, th)
    monthly = an.monthly_summary(d, th)
    clim = an.monthly_climatology(d)
    print("\nYEARLY SUMMARY")
    print(report.table_text(yearly, 20))
    print("\nAVERAGE MONTHLY CLIMATE")
    print(clim.to_string(index=False))
    p1 = report.save_table(yearly, s.out(), f"{s.city}_yearly_summary.csv")
    p2 = report.save_table(monthly, s.out(), f"{s.city}_monthly_summary.csv")
    p3 = plots.plot_monthly_climate(clim, s.city, s.out())
    m, years = an.month_year_matrix(d)
    p4 = plots.plot_heatmap(m, years, s.city, s.out())
    print(f"\nSaved: {p1}\n       {p2}\n       {p3}\n       {p4}")
    return yearly, monthly, clim


def moving_avg(s, window=None):
    if window is None:
        window = ask("Moving average window (days)",
                     lambda t: parse_int(t, 2, 365), default=s.cfg["moving_average_window"])
    d = s.selected()
    if window > len(d):
        print(f"  Window {window} is longer than the selected period ({len(d)} days).")
        return None
    # fill any remaining gap so the running sum is not broken by a NaN
    temps = d["temp_mean"].interpolate(limit_direction="both").to_numpy()
    ma = an.moving_average(temps, window)
    path = plots.plot_daily_with_ma(d["date"], temps, ma, window, s.city, s.out())
    valid = ma[~np.isnan(ma)]
    print(f"\n{window}-day moving average: lowest {valid.min():.2f} C, highest {valid.max():.2f} C")
    print(f"Saved: {path}")
    return ma


def trend(s):
    try:
        t = an.temperature_trend(s.selected())
    except ValueError as e:
        print(f"  Cannot compute trend: {e} (select a period of at least 3 full years)")
        return None
    print("\nLINEAR TREND OF YEARLY AVERAGE TEMPERATURE")
    for y, v in zip(t["years"], t["values"]):
        print(f"  {y}: {v:.2f} C")
    print(f"  Slope      : {t['slope']:+.4f} C per year  ({t['per_decade']:+.2f} C per decade)")
    print(f"  Intercept  : {t['intercept']:.3f}")
    print(f"  R-squared  : {t['r_squared']:.3f}")
    path = plots.plot_yearly_trend(t, s.city, s.out())
    print(f"Saved: {path}")
    return t


def extremes(s, ask_params=True):
    cfg = s.cfg
    if ask_params:
        cfg["heatwave_temp_threshold"] = ask("Heatwave temperature threshold (C)",
                                             lambda t: parse_float(t, 25, 55),
                                             default=cfg["heatwave_temp_threshold"])
        cfg["heatwave_min_days"] = ask("Minimum consecutive days",
                                       lambda t: parse_int(t, 1, 30),
                                       default=cfg["heatwave_min_days"])
    d = s.selected()
    hw = an.detect_heatwaves(d, cfg["heatwave_temp_threshold"], cfg["heatwave_min_days"])
    rain = an.heavy_rain_days(d, cfg["heavy_rain_threshold_mm"])
    dry = an.longest_dry_spell(d, cfg["dry_day_threshold_mm"]).get(s.city)

    print(f"\nHEATWAVE SPELLS (temp_max >= {cfg['heatwave_temp_threshold']} C "
          f"for >= {cfg['heatwave_min_days']} days): {len(hw)} found")
    print(report.table_text(hw))
    print(f"\nHEAVY RAIN DAYS (>= {cfg['heavy_rain_threshold_mm']} mm): {len(rain)} found")
    print(report.table_text(rain, 10))
    if dry:
        print(f"\nLongest dry spell: {dry['days']} days ({dry['start']} to {dry['end']})")
    report.save_table(hw, s.out(), f"{s.city}_heatwaves.csv")
    report.save_table(rain, s.out(), f"{s.city}_heavy_rain_days.csv")
    return hw, rain, dry


def anomalies(s, threshold=None):
    if threshold is None:
        threshold = ask("Z-score threshold", lambda t: parse_float(t, 0.5, 6),
                        default=s.cfg["zscore_threshold"])
    flagged, all_rows = an.zscore_anomalies(s.selected(), "temp_mean", threshold)
    warm = (flagged["z_score"] > 0).sum()
    print(f"\nANOMALOUS DAYS (|z| >= {threshold}): {len(flagged)}  "
          f"(warm: {warm}, cold: {len(flagged) - warm})")
    top = flagged.reindex(flagged["z_score"].abs().sort_values(ascending=False).index)
    print(report.table_text(top, 10))
    report.save_table(flagged, s.out(), f"{s.city}_anomalies.csv")
    path = plots.plot_anomalies(all_rows, flagged, "temp_mean", s.city, s.out())
    print(f"Saved: {path}")
    return flagged


def correlation(s):
    corr = an.correlation_matrix(s.selected(), NUMERIC_COLS)
    print("\nCORRELATION MATRIX (Pearson r)")
    print(corr.to_string())
    print("\nNotable pairs:")
    cols = NUMERIC_COLS
    for i in range(len(cols)):
        for j in range(i + 1, len(cols)):
            r = corr.iloc[i, j]
            if abs(r) >= 0.4 and not (cols[i].startswith("temp") and cols[j].startswith("temp")):
                print(f"  {cols[i]} vs {cols[j]}: r = {r:+.2f} ({an.describe_strength(r)})")
    path = plots.plot_correlation(corr, s.city, s.out())
    print(f"Saved: {path}")
    return corr


def compare(s):
    d = an.filter_data(s.data, None, s.start, s.end)
    comp = an.compare_cities(d, s.cfg["rainy_day_threshold_mm"], s.cfg["heatwave_temp_threshold"])
    print(f"\nCITY COMPARISON ({s.start} to {s.end})")
    print(comp.to_string(index=False))
    hottest = comp.loc[comp["avg_temp"].idxmax(), "city"]
    wettest = comp.loc[comp["avg_annual_rain_mm"].idxmax(), "city"]
    print(f"\nWarmest on average: {hottest}.  Most rainfall: {wettest}.")
    report.save_table(comp, s.out(), "city_comparison.csv")
    path = plots.plot_city_comparison(comp, s.out())
    print(f"Saved: {path}")
    return comp


def change_parameters(s):
    cfg = s.cfg
    print("Press Enter to keep the current value.")
    cfg["moving_average_window"] = ask("Moving average window (days)", lambda t: parse_int(t, 2, 365),
                                       default=cfg["moving_average_window"])
    cfg["heatwave_temp_threshold"] = ask("Heatwave threshold (C)", lambda t: parse_float(t, 25, 55),
                                         default=cfg["heatwave_temp_threshold"])
    cfg["heatwave_min_days"] = ask("Heatwave minimum days", lambda t: parse_int(t, 1, 30),
                                   default=cfg["heatwave_min_days"])
    cfg["heavy_rain_threshold_mm"] = ask("Heavy rain threshold (mm)", lambda t: parse_float(t, 1, 500),
                                         default=cfg["heavy_rain_threshold_mm"])
    cfg["zscore_threshold"] = ask("Z-score threshold", lambda t: parse_float(t, 0.5, 6),
                                  default=cfg["zscore_threshold"])
    print("Parameters updated for this session.")


def full_report(s):
    """Runs every analysis for the selected city/period without asking
    questions and writes the text report."""
    cfg = s.cfg
    d = s.selected()
    print(f"\nGenerating full report for {s.city} ({s.start} to {s.end}) ...")
    st_t = descriptive_stats(s, "temp_mean")
    st_r = an.describe(d["precipitation"])
    yearly, monthly, clim = monthly_yearly(s)
    moving_avg(s, cfg["moving_average_window"])
    t = trend(s)
    hw, rain, dry = extremes(s, ask_params=False)
    flagged = anomalies(s, cfg["zscore_threshold"])
    corr = correlation(s)
    comp = compare(s)
    plots.plot_histogram(d["temp_max"], s.city, s.out())
    report.save_table(d, s.out(), f"{s.city}_cleaned_data.csv")

    sections = [
        ("Data cleaning", cleaning_log_lines(s.log)),
        ("Mean temperature statistics", report.format_stats(st_t, "C")),
        ("Daily rainfall statistics", report.format_stats(st_r, "mm")),
        ("Yearly summary", report.table_text(yearly, 50).split("\n")),
        ("Average monthly climate", clim.to_string(index=False).split("\n")),
    ]
    if t:
        sections.append(("Temperature trend", [
            f"Slope: {t['slope']:+.4f} C/year ({t['per_decade']:+.2f} C/decade)",
            f"R-squared: {t['r_squared']:.3f}"]))
    sections += [
        (f"Heatwaves (>= {cfg['heatwave_temp_threshold']} C, >= {cfg['heatwave_min_days']} days)",
         report.table_text(hw, 50).split("\n")),
        (f"Heavy rain days (>= {cfg['heavy_rain_threshold_mm']} mm)",
         report.table_text(rain, 20).split("\n")),
        (f"Temperature anomalies (|z| >= {cfg['zscore_threshold']})",
         [f"{len(flagged)} days flagged"] + report.table_text(flagged, 20).split("\n")),
        ("Correlation matrix", corr.to_string().split("\n")),
        ("City comparison", comp.to_string(index=False).split("\n")),
    ]
    if t:
        sections.append(("Interpretation", an.interpret(s.city, st_t, t, hw, clim, dry, corr)))
        print("\nINTERPRETATION")
        for ln in sections[-1][1]:
            print("  * " + ln)
    path = report.write_text_report(s.out(), s.city, s.start, s.end, sections)
    print(f"\nFull report written to {path}")
    print(f"All charts and CSV files are in the '{s.out()}' folder.")


MENU = [
    ("Load / reload dataset", None),
    ("View cleaning log and data overview", show_overview),
    ("Select city and date period", select_city_period),
    ("Descriptive statistics of a variable", descriptive_stats),
    ("Monthly and yearly summary (+ heat-map)", monthly_yearly),
    ("Moving average of temperature", moving_avg),
    ("Temperature trend (linear regression)", trend),
    ("Heatwaves, heavy rain and dry spells", extremes),
    ("Temperature anomaly detection (z-score)", anomalies),
    ("Correlation between variables", correlation),
    ("Compare all cities", compare),
    ("Change analysis parameters", change_parameters),
    ("Generate full report (all analyses)", full_report),
]


def run_menu(s):
    while True:
        line("=")
        print(f" HISTORICAL WEATHER DATA ANALYSIS   |  {s.city}: {s.start} to {s.end}")
        line("=")
        for i, (label, _) in enumerate(MENU, start=1):
            print(f" {i:>2}. {label}")
        print("  0. Exit")
        choice = input("Enter choice: ").strip()
        if choice == "0":
            print("Goodbye.")
            break
        try:
            n = parse_int(choice, 1, len(MENU))
        except ValueError:
            print(f"  Invalid choice '{choice}'. Enter a number from 0 to {len(MENU)}.")
            continue
        try:
            if n == 1:
                p = input(f"CSV file path [{s.cfg['data_file']}]: ").strip()
                load_dataset(s, p or None)
            else:
                MENU[n - 1][1](s)
        except (FileNotFoundError, DataFormatError, ValueError) as e:
            print(f"  Error: {e}")
        except KeyboardInterrupt:
            print("\n  Cancelled.")
        input("\nPress Enter to continue...")


def build_arg_parser():
    p = argparse.ArgumentParser(description="Historical Weather Data Analysis Using CSV Files")
    p.add_argument("--config", default="config.json", help="path of the config file")
    p.add_argument("--file", help="CSV data file (overrides config)")
    p.add_argument("--city", help="city to analyse, e.g. Kolkata")
    p.add_argument("--start", help="start date YYYY-MM-DD")
    p.add_argument("--end", help="end date YYYY-MM-DD")
    p.add_argument("--auto", action="store_true", help="run the full report and exit")
    return p


def main(argv=None):
    args = build_arg_parser().parse_args(argv)
    # run from the project folder so relative paths in config.json work
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    try:
        cfg = load_config(args.config)
        s = Session(cfg)
        load_dataset(s, args.file)

        if args.city:
            s.city = parse_choice(args.city, sorted(s.data["city"].unique()))
        dmin, dmax = s.data["date"].min().date(), s.data["date"].max().date()
        if args.start:
            s.start = parse_date(args.start)
        if args.end:
            s.end = parse_date(args.end)
        check_date_range(s.start, s.end, dmin, dmax)
        if len(s.selected()) == 0:
            raise ValueError(f"No data for {s.city} between {s.start} and {s.end}.")
    except (FileNotFoundError, DataFormatError, ValueError) as e:
        print(f"Error: {e}")
        return 1

    if args.auto:
        full_report(s)
    else:
        try:
            run_menu(s)
        except (KeyboardInterrupt, EOFError):
            print("\nExiting.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
