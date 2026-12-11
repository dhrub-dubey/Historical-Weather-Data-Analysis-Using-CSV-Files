"""
report.py
Saving results: tables as CSV files and a plain-text summary report.
"""

import os
from datetime import datetime


def save_table(df, folder, name):
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, name)
    df.to_csv(path, index=False)
    return path


def format_stats(stats, unit=""):
    order = ["count", "mean", "median", "std", "min", "p10", "p90", "max", "range"]
    labels = {"p10": "10th percentile", "p90": "90th percentile", "std": "std deviation"}
    lines = []
    for k in order:
        v = stats[k]
        val = f"{v}" if k == "count" else f"{v:.2f} {unit}".rstrip()
        lines.append(f"  {labels.get(k, k):<16}: {val}")
    return lines


def table_text(df, max_rows=15):
    """DataFrame as fixed-width text (for console and the .txt report)."""
    if len(df) == 0:
        return "  (no rows)"
    shown = df.head(max_rows).to_string(index=False)
    if len(df) > max_rows:
        shown += f"\n  ... {len(df) - max_rows} more rows (see CSV file)"
    return shown


def write_text_report(folder, city, start, end, sections):
    """sections: list of (title, list_of_lines)"""
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"{city}_summary_report.txt")
    with open(path, "w", encoding="utf-8") as f:
        f.write("HISTORICAL WEATHER DATA ANALYSIS - SUMMARY REPORT\n")
        f.write(f"City   : {city}\n")
        f.write(f"Period : {start} to {end}\n")
        f.write(f"Created: {datetime.now():%Y-%m-%d %H:%M}\n")
        f.write("=" * 60 + "\n")
        for title, lines in sections:
            f.write(f"\n{title}\n" + "-" * len(title) + "\n")
            for line in lines:
                f.write(line + "\n")
    return path
