"""
plots.py
Charts drawn with matplotlib. Every function saves a PNG file into the
output folder and returns the file path.
"""

import os

import matplotlib
matplotlib.use("Agg")          # draw to files, no window needed
import matplotlib.pyplot as plt
import numpy as np

from src.analysis import MONTH_NAMES

DPI = 130


def _save(fig, folder, name):
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, name)
    fig.tight_layout()
    fig.savefig(path, dpi=DPI)
    plt.close(fig)
    return path


def plot_daily_with_ma(dates, values, ma, window, city, folder):
    fig, ax = plt.subplots(figsize=(11, 4.5))
    ax.plot(dates, values, color="#9ecae1", linewidth=0.7, label="Daily mean temperature")
    ax.plot(dates, ma, color="#d62728", linewidth=1.8, label=f"{window}-day moving average")
    ax.set_title(f"Daily Mean Temperature - {city}")
    ax.set_xlabel("Date")
    ax.set_ylabel("Temperature (°C)")
    ax.grid(alpha=0.3)
    ax.legend(loc="lower right")
    return _save(fig, folder, f"{city}_daily_temperature.png")


def plot_yearly_trend(trend, city, folder):
    years = np.array(trend["years"])
    vals = np.array(trend["values"])
    fit = trend["intercept"] + trend["slope"] * years
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.plot(years, vals, "o-", color="#1f77b4", label="Yearly average")
    ax.plot(years, fit, "--", color="#d62728",
            label=f"Trend: {trend['per_decade']:+.2f} °C/decade (R² = {trend['r_squared']:.2f})")
    ax.set_xticks(years)
    ax.set_title(f"Yearly Average Temperature and Linear Trend - {city}")
    ax.set_xlabel("Year")
    ax.set_ylabel("Temperature (°C)")
    ax.grid(alpha=0.3)
    ax.legend()
    return _save(fig, folder, f"{city}_yearly_trend.png")


def plot_monthly_climate(clim, city, folder):
    """Bars for rain + lines for max/min temperature on a second axis."""
    fig, ax1 = plt.subplots(figsize=(10, 4.8))
    x = np.arange(12)
    ax1.bar(x, clim["avg_rain_mm"], color="#6baed6", label="Average rainfall (mm)")
    ax1.set_ylabel("Rainfall (mm / month)")
    ax1.set_xticks(x)
    ax1.set_xticklabels(MONTH_NAMES)
    ax2 = ax1.twinx()
    ax2.plot(x, clim["avg_max"], "o-", color="#d62728", label="Average max temp")
    ax2.plot(x, clim["avg_min"], "s-", color="#2ca02c", label="Average min temp")
    ax2.set_ylabel("Temperature (°C)")
    ax1.set_title(f"Monthly Climate Profile - {city}")
    h1, l1 = ax1.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax1.legend(h1 + h2, l1 + l2, loc="upper left", fontsize=9)
    return _save(fig, folder, f"{city}_monthly_climate.png")


def plot_histogram(values, city, folder, column_label="Maximum temperature (°C)", bins=30):
    arr = np.asarray(values, dtype=float)
    arr = arr[~np.isnan(arr)]
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.hist(arr, bins=bins, color="#fd8d3c", edgecolor="white")
    ax.axvline(arr.mean(), color="black", linestyle="--", label=f"Mean = {arr.mean():.1f}")
    ax.set_title(f"Distribution of {column_label} - {city}")
    ax.set_xlabel(column_label)
    ax.set_ylabel("Number of days")
    ax.legend()
    return _save(fig, folder, f"{city}_histogram.png")


def plot_heatmap(matrix, years, city, folder):
    fig, ax = plt.subplots(figsize=(10, 5))
    im = ax.imshow(matrix, cmap="RdYlBu_r", aspect="auto")
    ax.set_xticks(range(12))
    ax.set_xticklabels(MONTH_NAMES)
    ax.set_yticks(range(len(years)))
    ax.set_yticklabels(years)
    for i in range(matrix.shape[0]):
        for j in range(matrix.shape[1]):
            if not np.isnan(matrix[i, j]):
                ax.text(j, i, f"{matrix[i, j]:.1f}", ha="center", va="center", fontsize=7)
    fig.colorbar(im, ax=ax, label="Mean temperature (°C)")
    ax.set_title(f"Monthly Mean Temperature by Year - {city}")
    return _save(fig, folder, f"{city}_heatmap.png")


def plot_correlation(corr, city, folder):
    labels = list(corr.columns)
    m = corr.to_numpy()
    fig, ax = plt.subplots(figsize=(7, 6))
    im = ax.imshow(m, cmap="coolwarm", vmin=-1, vmax=1)
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels(labels, rotation=40, ha="right")
    ax.set_yticks(range(len(labels)))
    ax.set_yticklabels(labels)
    for i in range(len(labels)):
        for j in range(len(labels)):
            ax.text(j, i, f"{m[i, j]:.2f}", ha="center", va="center", fontsize=8)
    fig.colorbar(im, ax=ax, label="Pearson r")
    ax.set_title(f"Correlation Between Weather Variables - {city}")
    return _save(fig, folder, f"{city}_correlation.png")


def plot_anomalies(all_rows, flagged, column, city, folder):
    fig, ax = plt.subplots(figsize=(11, 4.5))
    ax.plot(all_rows["date"], all_rows["z_score"], color="#bdbdbd", linewidth=0.6, label="z-score")
    warm = flagged[flagged["z_score"] > 0]
    cold = flagged[flagged["z_score"] < 0]
    ax.scatter(warm["date"], warm["z_score"], color="#d62728", s=14, label="Unusually warm")
    ax.scatter(cold["date"], cold["z_score"], color="#1f77b4", s=14, label="Unusually cold")
    ax.axhline(0, color="black", linewidth=0.6)
    ax.set_title(f"Temperature Anomalies (z-score vs. same month) - {city}")
    ax.set_xlabel("Date")
    ax.set_ylabel("z-score")
    ax.grid(alpha=0.3)
    ax.legend(loc="lower right", fontsize=9)
    return _save(fig, folder, f"{city}_anomalies.png")


def plot_city_comparison(comp, folder):
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
    cities = comp["city"]
    x = np.arange(len(cities))
    axes[0].bar(x - 0.2, comp["avg_max_temp"], 0.4, label="Avg max", color="#d62728")
    axes[0].bar(x + 0.2, comp["avg_temp"], 0.4, label="Avg mean", color="#fd8d3c")
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(cities)
    axes[0].set_ylabel("Temperature (°C)")
    axes[0].set_title("Temperature")
    axes[0].legend()
    axes[1].bar(x, comp["avg_annual_rain_mm"], color="#3182bd")
    axes[1].set_xticks(x)
    axes[1].set_xticklabels(cities)
    axes[1].set_ylabel("Rainfall (mm / year)")
    axes[1].set_title("Average Annual Rainfall")
    for i, v in enumerate(comp["avg_annual_rain_mm"]):
        axes[1].text(i, v, f"{v:.0f}", ha="center", va="bottom", fontsize=9)
    fig.suptitle("City Comparison")
    return _save(fig, folder, "city_comparison.png")
