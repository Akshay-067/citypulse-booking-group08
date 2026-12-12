"""
City Pulse Booking - Bronze Layer (Data Cleaning)
bronze.py: Reads data/raw_data.csv, applies the 10 cleaning objectives,
           exports data/bronze_data.csv
Usage: python scripts/bronze.py
"""

import numpy as np
import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
RAW_FILE = BASE_DIR / "data" / "raw_data.csv"
OUTPUT_FILE = BASE_DIR / "data" / "bronze_data.csv"

TEXT_COLUMNS = [
    "Booking_ID", "Appointment_Date", "Center_City", "Center_Zone", "Member_ID",
    "Membership_Tier", "Service_Category", "Package_Code", "Slots_Booked",
    "Slot_Fee", "Voucher_Discount", "Payment_Mode", "Booking_Status",
    "Experience_Rating", "Lead_Time_Days",
]

PAYMENT_MAP = {
    "cc": "Credit Card", "credit card": "Credit Card",
    "dc": "Debit Card", "debit card": "Debit Card",
    "wallet": "Digital Wallet", "digital wallet": "Digital Wallet",
    "venue": "Pay at Venue", "pay at venue": "Pay at Venue",
    "upi": "UPI",
}

CITY_MAP = {
    "mumbai": "Mumbai", "mumabi": "Mumbai",
    "pune": "Pune",
    "bengaluru": "Bengaluru", "bangalore": "Bengaluru",
    "delhi": "Delhi", "new delhi": "Delhi",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad",
}

ZONE_MAP = {
    "Mumbai": "West", "Pune": "West",
    "Bengaluru": "South", "Hyderabad": "South",
    "Delhi": "North",
}

WORD_NUMBERS = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5"}

MAX_DISCOUNT = 0.50
MAX_SLOTS = 20

audit_log = []


def parse_mixed_dates(series):
    """Parse the 4 raw date formats without swapping day and month.

    dayfirst=True is correct for DD/MM/YYYY but swaps day and month in
    year-first strings (2025-02-06 would become 2025-06-02), so year-first
    strings (YYYY-MM-DD, YYYY/MM/DD) are parsed with dayfirst=False.
    """
    series = series.str.strip()
    year_first = series.str.match(r"^\d{4}[-/]", na=False)
    parsed = pd.Series(pd.NaT, index=series.index, dtype="datetime64[ns]")
    parsed[year_first] = pd.to_datetime(series[year_first], format="mixed",
                                        dayfirst=False, errors="coerce")
    parsed[~year_first] = pd.to_datetime(series[~year_first], format="mixed",
                                         dayfirst=True, errors="coerce")
    return parsed


def log_step(step, df):
    """Record the row count after a cleaning step."""
    before = audit_log[-1][2] if audit_log else len(df)
    audit_log.append((step, before, len(df)))


# ---------------------------------------------------------------------------
# Cleaning steps
# ---------------------------------------------------------------------------

def deduplicate(df):
    """1. Remove exact duplicates, then keep the first valid record per Booking_ID."""
    df = df.drop_duplicates()

    # A record is "valid" if its date can be parsed and its slot count is usable.
    dates = parse_mixed_dates(df["Appointment_Date"])
    slots = pd.to_numeric(df["Slots_Booked"].str.strip().str.lower()
                          .replace(WORD_NUMBERS), errors="coerce")
    is_valid = dates.notna() & slots.between(1, MAX_SLOTS)

    # Valid rows sort ahead of invalid ones; the original order is kept otherwise.
    order = (~is_valid).astype(int).rename("_invalid")
    df = (df.assign(_invalid=order)
            .sort_values("_invalid", kind="stable")
            .drop_duplicates(subset="Booking_ID", keep="first")
            .sort_index()
            .drop(columns="_invalid"))
    return df


def standardize_text(df):
    """2. Strip whitespace, Title Case key columns, and standardize Payment_Mode."""
    for column in TEXT_COLUMNS:
        df[column] = df[column].str.strip()
        df[column] = df[column].replace("", np.nan)

    for column in ["Service_Category", "Membership_Tier", "Booking_Status"]:
        df[column] = df[column].str.title()

    df["Payment_Mode"] = df["Payment_Mode"].str.lower().map(PAYMENT_MAP).fillna("Unknown")
    return df


def normalize_city(df):
    """3. Map every city spelling to one of the 5 canonical names."""
    df["Center_City"] = df["Center_City"].str.lower().map(CITY_MAP)
    df = df.dropna(subset=["Center_City"])
    return df


def parse_dates(df):
    """4. Parse mixed date formats and drop rows that cannot be parsed."""
    df["Appointment_Date"] = parse_mixed_dates(df["Appointment_Date"])
    df = df.dropna(subset=["Appointment_Date"])
    return df


def sanitize_numbers(df):
    """5. Convert Slots_Booked, Slot_Fee and Lead_Time_Days to numbers."""
    df["Slots_Booked"] = pd.to_numeric(
        df["Slots_Booked"].str.lower().replace(WORD_NUMBERS), errors="coerce"
    )
    df["Slot_Fee"] = pd.to_numeric(
        df["Slot_Fee"].str.replace("$", "", regex=False)
                      .str.replace(",", "", regex=False)
                      .str.strip(),
        errors="coerce",
    )
    df["Lead_Time_Days"] = pd.to_numeric(
        df["Lead_Time_Days"].str.replace(r"\s*days?$", "", regex=True, case=False),
        errors="coerce",
    )
    df["Experience_Rating"] = pd.to_numeric(df["Experience_Rating"], errors="coerce")
    return df


def normalize_discount(df):
    """6. Turn Voucher_Discount into a decimal between 0.0 and 0.50."""
    def to_decimal(value):
        if pd.isna(value):
            return 0.0
        value = str(value)
        try:
            if value.endswith("%"):
                number = float(value[:-1]) / 100
            else:
                number = float(value)
                if number > 1:          # whole numbers such as 10 mean 10%
                    number = number / 100
        except ValueError:
            return 0.0
        if number < 0 or number > MAX_DISCOUNT:
            return 0.0
        return round(number, 4)

    df["Voucher_Discount"] = df["Voucher_Discount"].apply(to_decimal).astype(float)
    return df


def impute_domain_values(df):
    """7. Fill zone, member, tier and slot fee using business rules."""
    df["Center_Zone"] = df["Center_Zone"].fillna(df["Center_City"].map(ZONE_MAP))
    df["Member_ID"] = df["Member_ID"].fillna("WALK-IN")
    df["Membership_Tier"] = df["Membership_Tier"].fillna("Standard")

    df.loc[df["Slot_Fee"] <= 0, "Slot_Fee"] = np.nan
    package_median = df.groupby("Package_Code")["Slot_Fee"].transform("median")
    df["Slot_Fee"] = df["Slot_Fee"].fillna(package_median).round(2)
    return df


def filter_outliers(df):
    """8. Keep 1-20 slots, and replace negative lead times with the median."""
    df = df[(df["Slots_Booked"] > 0) & (df["Slots_Booked"] <= MAX_SLOTS)].copy()
    df["Slots_Booked"] = df["Slots_Booked"].astype(int)

    df.loc[df["Lead_Time_Days"] < 0, "Lead_Time_Days"] = np.nan
    median_lead = int(df["Lead_Time_Days"].median())
    df["Lead_Time_Days"] = df["Lead_Time_Days"].fillna(median_lead).astype(int)
    return df


def validate_ratings(df):
    """9. Blank out ratings outside 1-5, then fill with the service category median."""
    out_of_range = (df["Experience_Rating"] < 1.0) | (df["Experience_Rating"] > 5.0)
    df.loc[out_of_range, "Experience_Rating"] = np.nan
    category_median = df.groupby("Service_Category")["Experience_Rating"].transform("median")
    df["Experience_Rating"] = df["Experience_Rating"].fillna(category_median).round(1)
    return df


def verify_and_export(df):
    """10. Check for nulls, print the row audit, and save the clean file."""
    null_counts = df.isna().sum()
    assert null_counts.sum() == 0, f"Null values remain:\n{null_counts[null_counts > 0]}"

    df["Appointment_Date"] = df["Appointment_Date"].dt.strftime("%Y-%m-%d")
    df.to_csv(OUTPUT_FILE, index=False)

    print("\nBRONZE LAYER - ROW AUDIT")
    print("-" * 62)
    print(f"{'Step':<40}{'Before':>7}{'After':>7}{'Removed':>8}")
    print("-" * 62)
    for step, before, after in audit_log:
        print(f"{step:<40}{before:>7}{after:>7}{before - after:>8}")
    print("-" * 62)
    start, end = audit_log[0][1], audit_log[-1][2]
    print(f"{'TOTAL':<40}{start:>7}{end:>7}{start - end:>8}")
    print(f"\nRemaining nulls : {df.isna().sum().sum()}")
    print(f"Saved to        : {OUTPUT_FILE}")


def run_bronze():
    df = pd.read_csv(RAW_FILE, dtype=str)
    audit_log.append(("0. Load raw data", len(df), len(df)))

    steps = [
        ("1. Deduplicate bookings", deduplicate),
        ("2. Standardize text", standardize_text),
        ("3. Normalize city names", normalize_city),
        ("4. Parse dates (drop invalid)", parse_dates),
        ("5. Sanitize numeric strings", sanitize_numbers),
        ("6. Normalize voucher discount", normalize_discount),
        ("7. Domain-driven imputation", impute_domain_values),
        ("8. Filter slot / lead time outliers", filter_outliers),
        ("9. Validate experience ratings", validate_ratings),
    ]
    for name, step in steps:
        df = step(df)
        log_step(name, df)

    verify_and_export(df)


if __name__ == "__main__":
    run_bronze()
