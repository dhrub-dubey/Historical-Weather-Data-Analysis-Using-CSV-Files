"""
gui.py  -  Tkinter window for Historical Weather Data Analysis Using CSV Files

Start it with:
        python gui.py

The window calls the same analysis functions as the text menu in main.py.
Their printed output is captured and shown in the "Results" tab, and every
chart they save is listed in the "Charts" tab.
"""

import contextlib
import glob
import io
import os
import re
import sys
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from PIL import Image, ImageTk

import main as cli
from src import analysis as an
from src.cleaner import NUMERIC_COLS
from src.loader import load_config, DataFormatError
from src.validation import (parse_date, parse_int, parse_float,
                            parse_choice, check_date_range)

HERE = os.path.dirname(os.path.abspath(__file__))

# analysis parameters shown in the window: (config key, label, parser)
PARAMS = [
    ("moving_average_window", "Moving average window (days)", lambda t: parse_int(t, 2, 365)),
    ("heatwave_temp_threshold", "Heatwave threshold (°C)", lambda t: parse_float(t, 25, 55)),
    ("heatwave_min_days", "Heatwave minimum days", lambda t: parse_int(t, 1, 30)),
    ("heavy_rain_threshold_mm", "Heavy rain threshold (mm)", lambda t: parse_float(t, 1, 500)),
    ("zscore_threshold", "Z-score threshold", lambda t: parse_float(t, 0.5, 6)),
]

# errors that are the user's or the file's fault; anything else is a real bug
USER_ERRORS = (FileNotFoundError, DataFormatError, ValueError)


class WeatherApp:
    def __init__(self, root, config_path="config.json"):
        self.root = root
        self.cfg = load_config(config_path)
        self.s = cli.Session(self.cfg)
        self.charts = []          # chart files made in this session (newest last)
        self._photo = None        # keeps the shown image alive (Tkinter needs a reference)

        root.title("Historical Weather Data Analysis Using CSV Files")
        root.geometry("1280x780")
        root.minsize(1000, 640)
        self._build_layout()
        self.load()

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------
    def _build_layout(self):
        root = self.root

        # top bar: data file
        top = ttk.Frame(root, padding=(8, 8, 8, 4))
        top.pack(fill="x")
        ttk.Label(top, text="Data file:").pack(side="left")
        self.file_var = tk.StringVar(value=self.cfg["data_file"])
        ttk.Entry(top, textvariable=self.file_var, width=70).pack(side="left", padx=6)
        ttk.Button(top, text="Browse...", command=self.browse).pack(side="left")
        ttk.Button(top, text="Load", command=self.load).pack(side="left", padx=6)
        ttk.Button(top, text="Open output folder", command=self.open_output).pack(side="right")

        body = ttk.Frame(root, padding=(8, 0, 8, 0))
        body.pack(fill="both", expand=True)

        # left panel: selection, parameters and analysis buttons
        left = ttk.Frame(body)
        left.pack(side="left", fill="y", padx=(0, 8))

        sel = ttk.LabelFrame(left, text="City and period", padding=8)
        sel.pack(fill="x")
        self.city_var = tk.StringVar()
        self.start_var = tk.StringVar()
        self.end_var = tk.StringVar()
        self.column_var = tk.StringVar(value="temp_max")
        ttk.Label(sel, text="City").grid(row=0, column=0, sticky="w", pady=2)
        self.city_box = ttk.Combobox(sel, textvariable=self.city_var, width=16, state="readonly")
        self.city_box.grid(row=0, column=1, sticky="ew", pady=2)
        ttk.Label(sel, text="Start (YYYY-MM-DD)").grid(row=1, column=0, sticky="w", pady=2)
        ttk.Entry(sel, textvariable=self.start_var, width=18).grid(row=1, column=1, sticky="ew", pady=2)
        ttk.Label(sel, text="End (YYYY-MM-DD)").grid(row=2, column=0, sticky="w", pady=2)
        ttk.Entry(sel, textvariable=self.end_var, width=18).grid(row=2, column=1, sticky="ew", pady=2)
        ttk.Label(sel, text="Variable (statistics)").grid(row=3, column=0, sticky="w", pady=2)
        ttk.Combobox(sel, textvariable=self.column_var, values=NUMERIC_COLS, width=16,
                     state="readonly").grid(row=3, column=1, sticky="ew", pady=2)
        ttk.Button(sel, text="Apply selection", command=self.apply_selection).grid(
            row=4, column=0, columnspan=2, sticky="ew", pady=(6, 0))

        par = ttk.LabelFrame(left, text="Parameters", padding=8)
        par.pack(fill="x", pady=8)
        self.param_vars = {}
        for i, (key, label, _) in enumerate(PARAMS):
            ttk.Label(par, text=label).grid(row=i, column=0, sticky="w", pady=2)
            var = tk.StringVar(value=str(self.cfg[key]))
            ttk.Entry(par, textvariable=var, width=8).grid(row=i, column=1, sticky="e", pady=2)
            self.param_vars[key] = var

        act = ttk.LabelFrame(left, text="Analysis", padding=8)
        act.pack(fill="x")
        s = self.s
        self.actions = [
            ("Cleaning log and overview", lambda: cli.show_overview(s)),
            ("Descriptive statistics", lambda: cli.descriptive_stats(s, self.column_var.get())),
            ("Monthly and yearly summary", lambda: cli.monthly_yearly(s)),
            ("Moving average", lambda: cli.moving_avg(s, self.cfg["moving_average_window"])),
            ("Temperature trend", lambda: cli.trend(s)),
            ("Heatwaves, heavy rain, dry spells", lambda: cli.extremes(s, ask_params=False)),
            ("Anomaly detection (z-score)", lambda: cli.anomalies(s, self.cfg["zscore_threshold"])),
            ("Correlation between variables", lambda: cli.correlation(s)),
            ("Compare all cities", lambda: cli.compare(s)),
            ("Full report (all analyses)", lambda: cli.full_report(s)),
        ]
        for i, (title, func) in enumerate(self.actions):
            ttk.Button(act, text=title, command=lambda t=title, f=func: self.run_action(t, f)).grid(
                row=i // 2, column=i % 2, sticky="ew", padx=2, pady=2)
        act.columnconfigure((0, 1), weight=1, uniform="btn")

        # right panel: results text and charts
        self.tabs = ttk.Notebook(body)
        self.tabs.pack(side="left", fill="both", expand=True)

        res = ttk.Frame(self.tabs)
        self.text = tk.Text(res, wrap="none", font=("Consolas", 10), padx=6, pady=6)
        ys = ttk.Scrollbar(res, orient="vertical", command=self.text.yview)
        xs = ttk.Scrollbar(res, orient="horizontal", command=self.text.xview)
        self.text.configure(yscrollcommand=ys.set, xscrollcommand=xs.set)
        ys.pack(side="right", fill="y")
        xs.pack(side="bottom", fill="x")
        self.text.pack(fill="both", expand=True)
        self.text.tag_configure("title", font=("Consolas", 11, "bold"), foreground="#1f3a5f")
        self.text.tag_configure("error", foreground="#b00020")
        self.tabs.add(res, text="Results")

        ch = ttk.Frame(self.tabs)
        bar = ttk.Frame(ch, padding=4)
        bar.pack(fill="x")
        ttk.Label(bar, text="Chart:").pack(side="left")
        self.chart_var = tk.StringVar()
        self.chart_box = ttk.Combobox(bar, textvariable=self.chart_var, width=50, state="readonly")
        self.chart_box.pack(side="left", padx=6)
        self.chart_box.bind("<<ComboboxSelected>>", lambda e: self.show_chart(self.chart_var.get()))
        self.chart_label = ttk.Label(ch, anchor="center", text="No chart yet. Run an analysis first.")
        self.chart_label.pack(fill="both", expand=True)
        self.chart_label.bind("<Configure>", lambda e: self.show_chart(self.chart_var.get()))
        self.tabs.add(ch, text="Charts")

        self.status = tk.StringVar(value="Ready")
        ttk.Label(root, textvariable=self.status, relief="sunken", anchor="w",
                  padding=(6, 2)).pack(fill="x", side="bottom")

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def show_error(self, message):
        """Shows a message box. Kept in one place so tests can replace it."""
        self.status.set("Error: " + message)
        messagebox.showerror("Input error", message, parent=self.root)

    def write(self, title, body, error=False):
        self.text.delete("1.0", "end")
        self.text.insert("end", title + "\n", "title")
        self.text.insert("end", body, "error" if error else ())
        self.text.see("1.0")
        self.tabs.select(0)

    def capture(self, func):
        """Runs func and returns (result, everything it printed)."""
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            result = func()
        return result, buf.getvalue()

    # ------------------------------------------------------------------
    # Data file
    # ------------------------------------------------------------------
    def browse(self):
        path = filedialog.askopenfilename(
            title="Choose a weather CSV file", initialdir=os.path.join(HERE, "data"),
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")])
        if path:
            self.file_var.set(path)
            self.load()

    def load(self):
        path = self.file_var.get().strip()
        if not path:
            self.show_error("Enter or choose a CSV file first.")
            return False
        try:
            _, out = self.capture(lambda: cli.load_dataset(self.s, path))
        except USER_ERRORS as e:
            self.show_error(str(e))
            return False
        cities = sorted(self.s.data["city"].unique())
        self.city_box["values"] = cities
        self.city_var.set(self.s.city)
        self.start_var.set(str(self.s.start))
        self.end_var.set(str(self.s.end))
        _, overview = self.capture(lambda: cli.show_overview(self.s))
        self.write(f"Loaded {os.path.basename(path)}", out + "\n" + overview)
        self.status.set(f"{len(self.s.data)} clean rows, {len(cities)} cities, "
                        f"{self.s.start} to {self.s.end}")
        return True

    # ------------------------------------------------------------------
    # Reading and checking the input fields
    # ------------------------------------------------------------------
    def read_selection(self):
        """Checks city and dates. Raises ValueError with a readable message."""
        cities = sorted(self.s.data["city"].unique())
        city = parse_choice(self.city_var.get(), cities)
        try:
            start = parse_date(self.start_var.get())
        except ValueError as e:
            raise ValueError(f"Start date: {e}")
        try:
            end = parse_date(self.end_var.get())
        except ValueError as e:
            raise ValueError(f"End date: {e}")
        dmin, dmax = self.s.data["date"].min().date(), self.s.data["date"].max().date()
        check_date_range(start, end, dmin, dmax)
        if len(an.filter_data(self.s.data, city, start, end)) == 0:
            raise ValueError(f"No data for {city} between {start} and {end}.")
        self.s.city, self.s.start, self.s.end = city, start, end

    def read_params(self):
        """Checks every parameter box; the config is changed only if all are valid."""
        new = {}
        for key, label, parser in PARAMS:
            try:
                new[key] = parser(self.param_vars[key].get())
            except ValueError as e:
                raise ValueError(f"{label}: {e}")
        self.cfg.update(new)

    def apply_selection(self):
        if self.s.data is None:
            self.show_error("Load a data file first.")
            return False
        try:
            self.read_selection()
        except ValueError as e:
            self.show_error(str(e))
            return False
        self.status.set(f"Selected {self.s.city}, {self.s.start} to {self.s.end} "
                        f"({len(self.s.selected())} days)")
        return True

    # ------------------------------------------------------------------
    # Running an analysis
    # ------------------------------------------------------------------
    def run_action(self, title, func):
        if self.s.data is None:
            self.show_error("Load a data file first.")
            return False
        try:
            self.read_selection()
            self.read_params()
        except ValueError as e:
            self.show_error(str(e))
            return False

        self.status.set(f"Running: {title} ...")
        self.root.config(cursor="watch")
        self.root.update_idletasks()
        try:
            _, out = self.capture(func)
        except USER_ERRORS as e:
            self.write(title, f"Error: {e}\n", error=True)
            self.show_error(str(e))
            return False
        finally:
            self.root.config(cursor="")

        new_charts = re.findall(r"[\w:./\\-]+\.png", out)
        if title.startswith("Full report"):
            new_charts = sorted(glob.glob(os.path.join(self.s.out(), f"{self.s.city}_*.png")))
            new_charts.append(os.path.join(self.s.out(), "city_comparison.png"))
        for path in new_charts:
            path = os.path.normpath(path)
            if path in self.charts:
                self.charts.remove(path)
            self.charts.append(path)
        if self.charts:
            self.chart_box["values"] = [os.path.basename(p) for p in self.charts]
            self.chart_var.set(os.path.basename(new_charts[-1] if new_charts else self.charts[-1]))
            self.show_chart(self.chart_var.get())

        header = f"{title}  -  {self.s.city}, {self.s.start} to {self.s.end}"
        self.write(header, out)
        extra = f", {len(new_charts)} chart(s) in the Charts tab" if new_charts else ""
        self.status.set(f"Done: {title}{extra}")
        return True

    # ------------------------------------------------------------------
    # Charts and output folder
    # ------------------------------------------------------------------
    def show_chart(self, name):
        path = next((p for p in self.charts if os.path.basename(p) == name), None)
        if not path or not os.path.exists(path):
            return
        w = max(self.chart_label.winfo_width(), 200)
        h = max(self.chart_label.winfo_height(), 150)
        img = Image.open(path)
        scale = min(w / img.width, h / img.height, 1.0)
        img = img.resize((max(1, int(img.width * scale)), max(1, int(img.height * scale))), Image.LANCZOS)
        self._photo = ImageTk.PhotoImage(img)
        self.chart_label.configure(image=self._photo, text="")

    def open_output(self):
        folder = os.path.abspath(self.cfg["output_folder"])
        os.makedirs(folder, exist_ok=True)
        if hasattr(os, "startfile"):
            os.startfile(folder)
        else:
            self.status.set(f"Output folder: {folder}")


def main():
    os.chdir(HERE)                       # relative paths in config.json
    try:                                 # sharp text on high-DPI Windows screens
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass
    root = tk.Tk()
    try:
        WeatherApp(root)
    except USER_ERRORS as e:             # config.json missing or invalid
        root.withdraw()
        messagebox.showerror("Cannot start", str(e))
        root.destroy()
        return 1
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
