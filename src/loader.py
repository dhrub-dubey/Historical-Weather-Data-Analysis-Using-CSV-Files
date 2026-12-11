"""
loader.py
Reads the configuration file and the weather CSV file.
"""

import json
import os

import pandas as pd


class DataFormatError(Exception):
    """Raised when the CSV file does not have the structure we expect."""
    pass


def load_config(path="config.json"):
    if not os.path.isfile(path):
        raise FileNotFoundError(f"Config file not found: {path}")
    try:
        with open(path, "r", encoding="utf-8") as f:
            cfg = json.load(f)
    except json.JSONDecodeError as e:
        raise DataFormatError(f"Config file '{path}' is not valid JSON (line {e.lineno}).")

    # a few keys are absolutely needed, check them here so the program
    # fails early with a clear message
    for key in ["data_file", "output_folder", "required_columns", "valid_ranges"]:
        if key not in cfg:
            raise DataFormatError(f"Config file is missing the key '{key}'.")
    return cfg


def load_csv(path, required_columns):
    """
    Read the CSV into a DataFrame. Everything is read as text first
    (dtype=str) so that bad values do not crash pandas - the cleaner
    converts the columns to proper types afterwards.
    """
    if not path.lower().endswith(".csv"):
        raise DataFormatError(f"'{path}' is not a .csv file.")
    if not os.path.isfile(path):
        raise FileNotFoundError(f"Data file not found: {path}")
    if os.path.getsize(path) == 0:
        raise DataFormatError(f"The file '{path}' is empty.")

    try:
        df = pd.read_csv(path, dtype=str, skipinitialspace=True)
    except pd.errors.EmptyDataError:
        raise DataFormatError(f"The file '{path}' has no data.")
    except pd.errors.ParserError as e:
        raise DataFormatError(f"Could not parse '{path}': {e}")
    except UnicodeDecodeError:
        raise DataFormatError(f"'{path}' is not a UTF-8 text file.")

    # column names: remove spaces and make lower case so "Temp_Max " also works
    df.columns = [c.strip().lower() for c in df.columns]

    missing = [c for c in required_columns if c not in df.columns]
    if missing:
        raise DataFormatError("Missing required column(s): " + ", ".join(missing))

    if len(df) == 0:
        raise DataFormatError(f"The file '{path}' has a header but no rows.")

    return df[required_columns].copy()
