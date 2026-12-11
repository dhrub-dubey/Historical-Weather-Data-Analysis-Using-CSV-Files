"""
test_cases.py
Automated tests for the project. Every test method matches one row
(TC-01 ... TC-22) of the Software Test Plan (Test_Plan.xlsx).

Run from the project folder:
    python -m tests.test_cases

Besides the normal unittest result, the actual output observed in each
test is saved to output/test_results.csv so it can be copied into the
test plan.
"""

import csv
import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import date

import numpy as np
import pandas as pd

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_DIR)
os.chdir(PROJECT_DIR)

import main as app                                       # noqa: E402
from src import analysis as an                           # noqa: E402
from src.cleaner import clean_data                       # noqa: E402
from src.loader import load_config, load_csv, DataFormatError   # noqa: E402
from src.validation import parse_date, check_date_range  # noqa: E402

CFG = load_config("config.json")
COLS = CFG["required_columns"]
ACTUAL = {}          # test id -> actual output text


def record(tc, text):
    ACTUAL[tc] = text


def load_clean(path="data/weather_data.csv"):
    raw = load_csv(path, COLS)
    df, log = clean_data(raw, CFG["valid_ranges"], CFG["max_gap_to_fill_days"])
    return df, log


DATA, _ = load_clean()


class TestPlan(unittest.TestCase):

    # ---------------- FR-01 : loading ----------------
    def test_tc01_load_valid_file(self):
        raw = load_csv("data/weather_data.csv", COLS)
        cities = sorted(raw["city"].unique())
        record("TC-01", f"{len(raw)} rows, {len(raw.columns)} columns, cities = {', '.join(cities)}")
        self.assertEqual(len(raw), 14612)
        self.assertEqual(cities, ["Chennai", "Delhi", "Kolkata", "Mumbai"])

    def test_tc02_missing_file(self):
        with self.assertRaises(FileNotFoundError) as cm:
            load_csv("data/no_such_file.csv", COLS)
        record("TC-02", f"FileNotFoundError: {cm.exception}")
        self.assertIn("not found", str(cm.exception))

    def test_tc03_missing_column(self):
        tmp = os.path.join(tempfile.gettempdir(), "hwda_missing_col.csv")
        pd.read_csv("data/sample_dirty.csv").drop(columns=["humidity"]).to_csv(tmp, index=False)
        with self.assertRaises(DataFormatError) as cm:
            load_csv(tmp, COLS)
        record("TC-03", f"DataFormatError: {cm.exception}")
        self.assertIn("humidity", str(cm.exception))

    def test_tc04_empty_file(self):
        tmp = os.path.join(tempfile.gettempdir(), "hwda_empty.csv")
        open(tmp, "w").close()
        with self.assertRaises(DataFormatError) as cm:
            load_csv(tmp, COLS)
        tmp2 = os.path.join(tempfile.gettempdir(), "hwda_header_only.csv")
        with open(tmp2, "w") as f:
            f.write(",".join(COLS) + "\n")
        with self.assertRaises(DataFormatError) as cm2:
            load_csv(tmp2, COLS)
        tmpdir = tempfile.gettempdir() + os.sep
        record("TC-04", f"0-byte file -> {str(cm.exception).replace(tmpdir, '')} | "
                        f"header only -> {str(cm2.exception).replace(tmpdir, '')}")

    # ---------------- FR-02 : cleaning ----------------
    def test_tc05_cleaning_log(self):
        _, log = load_clean("data/sample_dirty.csv")
        record("TC-05", ", ".join(f"{k}={v}" for k, v in log.items()))
        self.assertEqual(log["rows_read"], 14)
        self.assertEqual(log["invalid_date_or_city_removed"], 2)
        self.assertEqual(log["non_numeric_values"], 1)
        self.assertEqual(log["missing_values_in_file"], 2)
        self.assertEqual(log["out_of_range_values"], 2)
        self.assertEqual(log["min_greater_than_max"], 1)
        self.assertEqual(log["duplicates_removed"], 1)
        self.assertEqual(log["values_interpolated"], 5)
        self.assertEqual(log["rows_after_cleaning"], 11)

    def test_tc06_interpolated_values(self):
        df, _ = load_clean("data/sample_dirty.csv")
        df = df.set_index("date")
        tmax = df.loc["2024-04-04", "temp_max"]
        hum = df.loc["2024-04-06", "humidity"]
        tmean = df.loc["2024-04-03", "temp_mean"]
        city = df.loc["2024-04-03", "city"]
        record("TC-06", f"temp_max(04-04)={tmax}, humidity(04-06)={hum}, "
                        f"temp_mean(04-03)={tmean}, city(04-03)='{city}'")
        self.assertAlmostEqual(tmax, 38.0, places=9)
        self.assertAlmostEqual(hum, 51.0, places=9)
        self.assertAlmostEqual(tmean, 31.5, places=9)
        self.assertEqual(city, "Testcity")

    # ---------------- FR-03 : input validation / filter ----------------
    def test_tc07_invalid_date_text(self):
        msgs = []
        for bad in ["2020-02-30", "31-12-2020", "abc"]:
            with self.assertRaises(ValueError) as cm:
                parse_date(bad)
            msgs.append(str(cm.exception))
        ok = parse_date("2020-02-29")
        record("TC-07", " | ".join(msgs) + f" | '2020-02-29' accepted as {ok}")
        self.assertEqual(ok, date(2020, 2, 29))

    def test_tc08_start_after_end(self):
        lo, hi = date(2015, 1, 1), date(2024, 12, 31)
        with self.assertRaises(ValueError) as cm:
            check_date_range(date(2022, 1, 1), date(2021, 1, 1), lo, hi)
        with self.assertRaises(ValueError) as cm2:
            check_date_range(date(2030, 1, 1), date(2031, 1, 1), lo, hi)
        record("TC-08", f"{cm.exception} | {cm2.exception}")

    def test_tc09_leap_year_filter(self):
        d = an.filter_data(DATA, "Kolkata", date(2020, 1, 1), date(2020, 12, 31))
        one = an.filter_data(DATA, "Kolkata", date(2024, 12, 31), date(2024, 12, 31))
        record("TC-09", f"Kolkata 2020 rows = {len(d)}; single-day period rows = {len(one)}")
        self.assertEqual(len(d), 366)
        self.assertEqual(len(one), 1)

    # ---------------- FR-04 : statistics ----------------
    def test_tc10_describe_known_values(self):
        st = an.describe([10, 20, 30, 40, 50, np.nan])
        record("TC-10", f"count={st['count']}, mean={st['mean']}, median={st['median']}, "
                        f"std={st['std']:.4f}, min={st['min']}, max={st['max']}")
        self.assertEqual(st["count"], 5)
        self.assertAlmostEqual(st["mean"], 30.0, places=9)
        self.assertAlmostEqual(st["std"], 15.8114, places=4)
        self.assertAlmostEqual(st["std"], np.std([10, 20, 30, 40, 50], ddof=1), places=9)

    def test_tc11_describe_no_values(self):
        with self.assertRaises(ValueError) as cm:
            an.describe([np.nan, np.nan])
        st1 = an.describe([25.0])
        record("TC-11", f"all-NaN -> ValueError: {cm.exception} | single value -> mean={st1['mean']}, std={st1['std']}")
        self.assertEqual(st1["std"], 0.0)

    # ---------------- FR-05 : aggregation ----------------
    def test_tc12_yearly_rain_total(self):
        d = an.filter_data(DATA, "Kolkata", date(2024, 1, 1), date(2024, 12, 31))
        y = an.yearly_summary(d)
        direct = round(d["precipitation"].sum(), 2)
        months = an.monthly_summary(d)["total_rain_mm"].sum()
        record("TC-12", f"yearly total = {y['total_rain_mm'].iloc[0]} mm, sum of daily = {direct} mm, "
                        f"sum of 12 monthly totals = {months:.2f} mm, days = {y['days'].iloc[0]}")
        self.assertAlmostEqual(y["total_rain_mm"].iloc[0], direct, delta=0.01)
        self.assertAlmostEqual(months, direct, delta=0.05)
        self.assertEqual(y["days"].iloc[0], 366)

    # ---------------- FR-06 : moving average ----------------
    def test_tc13_moving_average(self):
        ma = an.moving_average([1, 2, 3, 4, 5], 3)
        ma1 = an.moving_average([1, 2, 3], 1)
        record("TC-13", f"window 3 -> {np.round(ma, 4).tolist()} | window 1 -> {ma1.tolist()}")
        self.assertTrue(np.isnan(ma[0]) and np.isnan(ma[1]))
        np.testing.assert_allclose(ma[2:], [2, 3, 4], atol=1e-12)
        np.testing.assert_allclose(ma1, [1, 2, 3])

    def test_tc14_moving_average_bad_window(self):
        msgs = []
        for w in [0, 10, 2.5]:
            with self.assertRaises(ValueError) as cm:
                an.moving_average([1, 2, 3, 4, 5], w)
            msgs.append(f"w={w}: {cm.exception}")
        record("TC-14", " | ".join(msgs))

    # ---------------- FR-07 : trend ----------------
    def test_tc15_linear_trend(self):
        x = np.arange(2015, 2025)
        t = an.linear_trend(x, 2 * x + 1)
        real = an.temperature_trend(an.filter_data(DATA, "Kolkata"))
        b_np, a_np = np.polyfit(real["years"], real["values"], 1)
        diff = abs(real["slope"] - b_np)
        record("TC-15", f"y=2x+1 -> slope={t['slope']:.6f}, intercept={t['intercept']:.6f}, R2={t['r_squared']:.6f} | "
                        f"Kolkata slope={real['slope']:.6f} C/yr vs numpy.polyfit {b_np:.6f} (diff {diff:.1e})")
        self.assertAlmostEqual(t["slope"], 2.0, places=9)
        self.assertAlmostEqual(t["intercept"], 1.0, places=6)
        self.assertAlmostEqual(t["r_squared"], 1.0, places=9)
        self.assertLess(diff, 1e-9)

    # ---------------- FR-08 : heatwaves ----------------
    def test_tc16_heatwave_boundaries(self):
        dates = pd.date_range("2024-05-01", periods=10)
        tmax = [39.9, 40.0, 40.0, 40.0, 30, 41, 42, 30, 45, 45]
        df = pd.DataFrame({"city": "T", "date": dates, "temp_max": tmax})
        hw = an.detect_heatwaves(df, 40.0, 3)
        # same values but day 3 missing from the file -> run is broken
        hw_gap = an.detect_heatwaves(df.drop(index=2), 40.0, 3)
        record("TC-16", f"spells found = {len(hw)} ({hw.iloc[0]['start_date']} to {hw.iloc[0]['end_date']}, "
                        f"{hw.iloc[0]['days']} days); with a missing date inside the run = {len(hw_gap)} spells")
        self.assertEqual(len(hw), 1)
        self.assertEqual(hw.iloc[0]["days"], 3)
        self.assertEqual(len(hw_gap), 0)

    # ---------------- FR-09 : anomalies ----------------
    def test_tc17_zscore(self):
        with self.assertRaises(ValueError) as cm:
            an.zscore_anomalies(DATA, "temp_mean", 0)
        k = an.filter_data(DATA, "Kolkata")
        flagged, rows = an.zscore_anomalies(k, "temp_mean", 2.5)
        # check one z value by hand
        r = rows.iloc[100]
        same_month = k[k["date"].dt.month == r["date"].month]["temp_mean"]
        z_hand = (r["temp_mean"] - same_month.mean()) / same_month.std()
        record("TC-17", f"threshold 0 -> {cm.exception} | threshold 2.5 -> {len(flagged)} days flagged | "
                        f"z(row 100) program={r['z_score']:.6f}, by hand={z_hand:.6f}")
        self.assertTrue((flagged["z_score"].abs() >= 2.5).all())
        self.assertAlmostEqual(r["z_score"], z_hand, places=9)

    # ---------------- FR-10 : correlation ----------------
    def test_tc18_pearson(self):
        k = an.filter_data(DATA, "Kolkata")
        r = an.pearson(k["precipitation"], k["humidity"])
        r_np = np.corrcoef(k["precipitation"], k["humidity"])[0, 1]
        m = an.correlation_matrix(k, ["temp_max", "humidity", "precipitation"])
        record("TC-18", f"r(precipitation, humidity) program={r:.6f}, numpy={r_np:.6f}; "
                        f"matrix diagonal={np.diag(m.to_numpy()).tolist()}, symmetric={np.allclose(m, m.T)}")
        self.assertAlmostEqual(r, r_np, places=9)
        self.assertTrue(np.allclose(m, m.T))

    # ---------------- FR-11 : city comparison ----------------
    def test_tc19_city_comparison(self):
        comp = an.compare_cities(DATA)
        wettest = comp.loc[comp["avg_annual_rain_mm"].idxmax(), "city"]
        hottest_days = comp.loc[comp["days_above_40C_per_year"].idxmax(), "city"]
        coldest = comp.loc[comp["lowest_temp"].idxmin(), "city"]
        record("TC-19", f"{len(comp)} cities; most rain = {wettest}; most days above 40 C = {hottest_days}; "
                        f"lowest temperature = {coldest} ({comp['lowest_temp'].min()} C)")
        self.assertEqual(len(comp), 4)
        self.assertEqual(wettest, "Mumbai")
        self.assertEqual(hottest_days, "Delhi")

    # ---------------- FR-12/13/14 : full run ----------------
    def test_tc20_full_run_and_errors(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code_ok = app.main(["--auto", "--city", "delhi", "--start", "2020-01-01", "--end", "2022-12-31"])
            code_city = app.main(["--auto", "--city", "Paris"])
            code_date = app.main(["--auto", "--start", "2024-13-01"])
        out = buf.getvalue()
        files = ["Delhi_summary_report.txt", "Delhi_yearly_trend.png", "Delhi_heatmap.png",
                 "Delhi_heatwaves.csv", "city_comparison.png"]
        exist = all(os.path.isfile(os.path.join("output", f)) for f in files)
        errors = [ln for ln in out.splitlines() if ln.startswith("Error:")]
        record("TC-20", f"valid run exit code={code_ok}, output files present={exist} | "
                        f"'Paris' exit code={code_city} | bad date exit code={code_date} | " + " ; ".join(errors))
        self.assertEqual(code_ok, 0)
        self.assertTrue(exist)
        self.assertEqual(code_city, 1)
        self.assertEqual(code_date, 1)

    # ---------------- FR-17 : Tkinter window ----------------
    def _gui(self):
        import tkinter as tk
        import gui
        root = tk.Tk()
        root.withdraw()                      # no window needed for the test
        self.addCleanup(root.destroy)
        w = gui.WeatherApp(root)
        errors = []
        w.show_error = errors.append         # collect messages instead of pop-ups
        return w, errors

    def test_tc21_gui_analyses(self):
        w, errors = self._gui()
        w.city_var.set("Mumbai")
        w.start_var.set("2019-01-01")
        w.end_var.set("2023-12-31")
        w.column_var.set("precipitation")
        ok_stats = w.run_action(*w.actions[1])
        text = w.text.get("1.0", "end")
        ok_trend = w.run_action(*w.actions[4])
        chart = w.chart_var.get()
        record("TC-21", f"cities in list = {', '.join(w.city_box['values'])} | statistics ok={ok_stats}, "
                        f"results start with '{text.splitlines()[0]}' | trend ok={ok_trend}, "
                        f"chart shown = {chart} | errors = {len(errors)}")
        self.assertTrue(ok_stats and ok_trend)
        self.assertIn("Statistics of precipitation for Mumbai", text)
        self.assertEqual(chart, "Mumbai_yearly_trend.png")
        self.assertEqual(errors, [])

    def test_tc22_gui_invalid_inputs(self):
        w, errors = self._gui()
        w.start_var.set("2021-02-29")                        # not a real date
        a = w.run_action(*w.actions[1])
        w.start_var.set("2024-01-01")
        w.end_var.set("2023-01-01")                          # start after end
        b = w.run_action(*w.actions[1])
        w.end_var.set("2024-12-31")
        w.param_vars["moving_average_window"].set("0")       # below the allowed range
        c = w.run_action(*w.actions[3])
        w.param_vars["moving_average_window"].set("30")
        w.file_var.set("data/no_such_file.csv")
        d = w.load()
        record("TC-22", f"returned {a}, {b}, {c}, {d} | " + " ; ".join(errors))
        self.assertEqual([a, b, c, d], [False] * 4)
        self.assertEqual(len(errors), 4)
        self.assertEqual(w.cfg["moving_average_window"], 30)  # bad value was not stored


def save_results(result):
    failed = {t.id().split(".")[-1][5:9].upper() for t, _ in result.failures + result.errors}
    os.makedirs("output", exist_ok=True)
    path = os.path.join("output", "test_results.csv")
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["test_case", "status", "actual_output"])
        for tc in sorted(ACTUAL):
            status = "Fail" if tc.replace("-", "") in failed else "Pass"
            w.writerow([tc, status, ACTUAL[tc]])
    print(f"\nActual outputs saved to {path}")


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(TestPlan)
    res = unittest.TextTestRunner(verbosity=2).run(suite)
    save_results(res)
    sys.exit(0 if res.wasSuccessful() else 1)
