# Historical Weather Data Analysis Using CSV Files

Mini-project for **IT Workshop (Sci Lab/MATLAB/Python/R), PCC CS(AIML)393**, Academic Session 2026–2027.

A Python program (text menu or Tkinter window) that reads ten years (2015–2024) of daily weather records for
Kolkata, Delhi, Mumbai and Chennai from a CSV file, cleans the data, and then works out
statistics, monthly/yearly summaries, temperature trends, heatwaves, heavy-rain days, dry
spells, unusual (anomalous) days and correlations. Results are shown as tables on screen,
saved as CSV files and drawn as PNG charts, which the window can also display.

---

## 1. Software needed

| Item | Version used |
|------|--------------|
| Python | 3.10.0 (any 3.9 or newer should work) |
| pandas | 2.3.3 |
| numpy | 2.2.6 |
| matplotlib | 3.10.9 |
| pillow | 11.3.0 (shows charts inside the window) |
| tkinter | comes with Python on Windows/macOS; on Linux: `sudo apt install python3-tk` |
| OS | Windows 11 (also runs on Linux / macOS) |

No internet connection is needed to run the program. The dataset is already in `data/`.

## 2. Setup

Open a terminal inside this folder and run:

```
pip install -r requirements.txt
```

(Optional) use a virtual environment first:

```
python -m venv venv
venv\Scripts\activate          (Windows)
source venv/bin/activate       (Linux / macOS)
pip install -r requirements.txt
```

## 3. How to run

**Entry files:** `main.py` (text menu and one-command report) and `gui.py` (Tkinter window).
Both use the same analysis code, so they give the same results.

### a) Interactive menu

```
python main.py
```

```
============================================================
 HISTORICAL WEATHER DATA ANALYSIS   |  Chennai: 2015-01-01 to 2024-12-31
============================================================
  1. Load / reload dataset
  2. View cleaning log and data overview
  3. Select city and date period
  4. Descriptive statistics of a variable
  5. Monthly and yearly summary (+ heat-map)
  6. Moving average of temperature
  7. Temperature trend (linear regression)
  8. Heatwaves, heavy rain and dry spells
  9. Temperature anomaly detection (z-score)
 10. Correlation between variables
 11. Compare all cities
 12. Change analysis parameters
 13. Generate full report (all analyses)
  0. Exit
```

Start with option **3** to pick a city and period, then use any other option.
Pressing Enter at a prompt keeps the value shown in square brackets.

### b) Full report in one command

```
python main.py --auto --city Kolkata
python main.py --auto --city Delhi --start 2020-01-01 --end 2022-12-31
```

Other options: `--file path/to/other.csv` (use a different CSV with the same columns) and
`--config other_config.json`.

### c) Tkinter window (GUI)

```
python gui.py
```

The window loads `data/weather_data.csv` on start-up and shows the cleaning log.

- **Top bar:** data-file path, *Browse...* and *Load* to open another CSV, *Open output folder*.
- **Left panel:** city, start and end date (YYYY-MM-DD), variable for statistics, five parameter
  boxes and ten analysis buttons (cleaning log, statistics, monthly/yearly summary, moving
  average, trend, heatwaves/rain/dry spells, anomalies, correlation, city comparison, full report).
- **Results tab:** the text output of the last button pressed.
- **Charts tab:** every chart made in this session; pick one from the list to view it.

Every field is checked when a button is pressed. A wrong value (for example `2021-02-29` or a
window of `0`) opens an error dialog naming the field, and nothing is run.

## 4. Expected sample output

`python main.py --auto --city Kolkata` prints (shortened):

```
Loaded 14612 clean rows. Cities: Chennai, Delhi, Kolkata, Mumbai
Statistics of temp_mean for Kolkata (2015-01-01 to 2024-12-31)
  mean            : 26.05 C
  std deviation   : 4.07 C
...
  Slope      : +0.0113 C per year  (+0.11 C per decade)
  R-squared  : 0.019
HEATWAVE SPELLS (temp_max >= 40.0 C for >= 3 days): 3 found
Kolkata 2023-04-12 2023-04-21    10       42.6
...
Warmest on average: Chennai.  Most rainfall: Mumbai.
Full report written to output\Kolkata_summary_report.txt
```

and creates these files in `output/`:

| File | Content |
|------|---------|
| `<City>_summary_report.txt` | all results + interpretation in words |
| `<City>_cleaned_data.csv` | cleaned daily data of the selected period |
| `<City>_yearly_summary.csv`, `<City>_monthly_summary.csv` | aggregated tables |
| `<City>_heatwaves.csv`, `<City>_heavy_rain_days.csv`, `<City>_anomalies.csv` | detected events |
| `city_comparison.csv` | one row per city |
| `<City>_daily_temperature.png` | daily temperature + moving average |
| `<City>_yearly_trend.png` | yearly average with regression line |
| `<City>_monthly_climate.png` | rainfall bars + max/min temperature lines |
| `<City>_heatmap.png` | year × month temperature grid |
| `<City>_histogram.png`, `<City>_correlation.png`, `<City>_anomalies.png`, `city_comparison.png` | other charts |

## 5. Running the tests

```
python -m tests.test_cases
```

Runs 22 test cases (TC-01 to TC-22, same IDs as in the test plan; TC-21 and TC-22 test the window) with valid, invalid and
boundary inputs. The actual output of each test is written to `output/test_results.csv`.

## 6. Folder structure

```
Project/
├── main.py              entry point: menu + command-line options
├── gui.py               entry point: Tkinter window (same analyses, buttons and tabs)
├── config.json          file paths, valid ranges and analysis parameters
├── fetch_dataset.py     script used to download the dataset (run once, not needed again)
├── requirements.txt
├── data/
│   ├── weather_data.csv   main dataset, 14,612 rows (4 cities x 3,653 days)
│   └── sample_dirty.csv   small file with deliberate errors, used to test cleaning
├── src/
│   ├── loader.py        read config and CSV, check columns
│   ├── cleaner.py       data cleaning and preprocessing
│   ├── analysis.py      statistics, moving average, regression, spells, z-score, correlation
│   ├── plots.py         matplotlib charts
│   ├── report.py        CSV and text report writing
│   └── validation.py    checking user input
├── tests/
│   └── test_cases.py    automated test cases
└── output/              generated results (created when the program runs)
```

## 7. Parameters (config.json)

| Key | Default | Meaning |
|-----|---------|---------|
| `moving_average_window` | 30 | days in the moving average |
| `heatwave_temp_threshold` | 40.0 | °C, max temperature for a hot day |
| `heatwave_min_days` | 3 | hot days in a row to count as a heatwave |
| `heavy_rain_threshold_mm` | 64.5 | mm/day (IMD "heavy rain" lower limit) |
| `rainy_day_threshold_mm` | 2.5 | mm/day (IMD rainy-day definition) |
| `dry_day_threshold_mm` | 1.0 | mm/day, below this a day counts as dry |
| `zscore_threshold` | 2.5 | |z| at or above this marks an anomaly |
| `max_gap_to_fill_days` | 7 | longest gap filled by interpolation |
| `valid_ranges` | see file | values outside these limits are treated as errors |

These can also be changed while the program is running (menu option 12, or the parameter
boxes in the window).

## 8. Dataset

Daily data from the **Open-Meteo Historical Weather API** (https://open-meteo.com), which is
based on the ERA5 reanalysis of ECMWF. Licence: CC BY 4.0. It is gridded model data for the
city coordinates, not readings from a single weather station, so values can differ a little
from IMD station records.

Columns: `date, city, temp_max, temp_min, temp_mean` (°C), `precipitation` (mm),
`humidity` (% mean relative humidity), `wind_speed_max` (km/h).
