"""
fetch_dataset.py
----------------
Downloads the historical daily weather data used in this project from the
Open-Meteo Historical Weather API (https://open-meteo.com/en/docs/historical-weather-api)
and saves it as one combined CSV file: data/weather_data.csv

This script only needs to be run once (the CSV is already included in the
data folder). It is kept here so that the dataset can be re-created.

Usage:
    python fetch_dataset.py
"""

import csv
import io
import os
import urllib.request

# Cities used in the project and their coordinates (latitude, longitude)
CITIES = {
    "Kolkata": (22.5726, 88.3639),
    "Delhi": (28.6139, 77.2090),
    "Mumbai": (19.0760, 72.8777),
    "Chennai": (13.0827, 80.2707),
}

START_DATE = "2015-01-01"
END_DATE = "2024-12-31"

DAILY_VARS = [
    "temperature_2m_max",
    "temperature_2m_min",
    "temperature_2m_mean",
    "precipitation_sum",
    "relative_humidity_2m_mean",
    "wind_speed_10m_max",
]

# the API column names are long, so they are renamed to short names
OUT_HEADER = ["date", "city", "temp_max", "temp_min", "temp_mean",
              "precipitation", "humidity", "wind_speed_max"]

BASE_URL = "https://archive-api.open-meteo.com/v1/archive"


def build_url(lat, lon):
    params = (
        f"?latitude={lat}&longitude={lon}"
        f"&start_date={START_DATE}&end_date={END_DATE}"
        f"&daily={','.join(DAILY_VARS)}"
        f"&timezone=Asia%2FKolkata&format=csv"
    )
    return BASE_URL + params


def download_city(city, lat, lon):
    url = build_url(lat, lon)
    print(f"Downloading {city} ...")
    with urllib.request.urlopen(url, timeout=60) as resp:
        text = resp.read().decode("utf-8")

    # The CSV from Open-Meteo has a small location block first, then a blank
    # line, then the actual daily table. We only need the daily table.
    parts = text.strip().split("\n\n")
    table = parts[-1]
    reader = csv.reader(io.StringIO(table))
    next(reader)  # skip API header
    rows = []
    for r in reader:
        if not r:
            continue
        rows.append([r[0], city] + r[1:])
    print(f"   {len(rows)} rows")
    return rows


def main():
    os.makedirs("data", exist_ok=True)
    all_rows = []
    for city, (lat, lon) in CITIES.items():
        all_rows.extend(download_city(city, lat, lon))

    out_path = os.path.join("data", "weather_data.csv")
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(OUT_HEADER)
        w.writerows(all_rows)
    print(f"Saved {len(all_rows)} rows to {out_path}")


if __name__ == "__main__":
    main()
