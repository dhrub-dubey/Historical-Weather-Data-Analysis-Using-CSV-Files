"""
validation.py
Functions that check values typed by the user. Each parse_* function
raises ValueError with a clear message; the ask_* functions keep asking
until a valid value is entered (or the user presses Enter for the default).
"""

from datetime import datetime


def parse_date(text):
    text = text.strip()
    try:
        return datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError:
        raise ValueError(f"'{text}' is not a valid date. Use YYYY-MM-DD, e.g. 2020-05-31.")


def check_date_range(start, end, data_min, data_max):
    if start > end:
        raise ValueError("Start date must not be after end date.")
    if end < data_min or start > data_max:
        raise ValueError(f"Dates are outside the data period ({data_min} to {data_max}).")


def parse_int(text, low=None, high=None):
    text = text.strip()
    try:
        value = int(text)
    except ValueError:
        raise ValueError(f"'{text}' is not a whole number.")
    if low is not None and value < low:
        raise ValueError(f"Value must be at least {low}.")
    if high is not None and value > high:
        raise ValueError(f"Value must be at most {high}.")
    return value


def parse_float(text, low=None, high=None):
    text = text.strip()
    try:
        value = float(text)
    except ValueError:
        raise ValueError(f"'{text}' is not a number.")
    if value != value:  # NaN check
        raise ValueError("NaN is not allowed.")
    if low is not None and value < low:
        raise ValueError(f"Value must be at least {low}.")
    if high is not None and value > high:
        raise ValueError(f"Value must be at most {high}.")
    return value


def parse_choice(text, options):
    """Case-insensitive match of text against a list of allowed options."""
    t = text.strip().lower()
    for opt in options:
        if opt.lower() == t:
            return opt
    raise ValueError(f"'{text.strip()}' is not one of: {', '.join(options)}")


def ask(prompt, parser, default=None, input_func=input):
    """
    Generic input loop. parser is one of the parse_* functions (wrapped with
    a lambda when extra arguments are needed). Empty input returns default.
    """
    while True:
        suffix = f" [{default}]" if default is not None else ""
        text = input_func(f"{prompt}{suffix}: ")
        if text.strip() == "" and default is not None:
            return default
        try:
            return parser(text)
        except ValueError as e:
            print(f"  Invalid input: {e}")
