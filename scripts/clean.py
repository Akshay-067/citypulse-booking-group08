"""
City Pulse Booking — Data Cleaning Pipeline
clean.py: Reads raw_data.csv, applies 10 cleaning objectives,
          exports data/cleaned_booking_data.csv
"""

import pandas as pd
import numpy as np
import os

# ── Paths ──────────────────────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_PATH = os.path.join(BASE_DIR, "data", "raw_data.csv")
OUT_PATH = os.path.join(BASE_DIR, "data", "cleaned_booking_data.csv")

# ── Load ───────────────────────────────────────────────────────────────────
df = pd.read_csv(RAW_PATH, dtype=str)
initial_rows = len(df)
print(f"\n{'='*60}")
print(f"  CITY PULSE BOOKING — CLEANING PIPELINE")
print(f"{'='*60}")
print(f"[LOAD] Raw records loaded : {initial_rows}")

# ══════════════════════════════════════════════════════════════════════════
# OBJECTIVE 1 — Booking Deduplication
# ══════════════════════════════════════════════════════════════════════════
before = len(df)
df = df.drop_duplicates()
after_exact = len(df)

# Keep first occurrence of each Booking_ID
df = df.drop_duplicates(subset=["Booking_ID"], keep="first")
after_id = len(df)

print(f"\n[OBJ 1] Deduplication")
print(f"        Exact duplicate rows removed : {before - after_exact}")
print(f"        Duplicate Booking_ID removed : {after_exact - after_id}")

# ══════════════════════════════════════════════════════════════════════════
# OBJECTIVE 2 — Whitespace & Text Standardization
# ══════════════════════════════════════════════════════════════════════════
# Strip whitespace from all string columns
str_cols = df.select_dtypes(include="object").columns
df[str_cols] = df[str_cols].apply(lambda c: c.str.strip())

# Title Case for Membership_Tier and Service_Category
df["Membership_Tier"] = df["Membership_Tier"].str.title()
df["Service_Category"] = df["Service_Category"].str.title()

# Normalize Booking_Status
status_map = {
    "attended": "Attended", "no-show": "No-Show", "noshow": "No-Show",
    "no show": "No-Show", "cancelled": "Cancelled", "canceled": "Cancelled",
    "rescheduled": "Rescheduled"
}
df["Booking_Status"] = df["Booking_Status"].str.lower().map(
    lambda x: status_map.get(x, x.title()) if pd.notna(x) else x
)

# Normalize Payment_Mode
payment_map = {
    "cc": "Credit Card", "credit card": "Credit Card",
    "dc": "Debit Card", "debit card": "Debit Card",
    "wallet": "Digital Wallet", "digital wallet": "Digital Wallet",
    "venue": "Pay at Venue", "pay at venue": "Pay at Venue",
    "upi": "UPI"
}
df["Payment_Mode"] = df["Payment_Mode"].str.lower().map(
    lambda x: payment_map.get(x, "Unknown") if pd.notna(x) else "Unknown"
)

print(f"\n[OBJ 2] Text Standardization — done")

# ══════════════════════════════════════════════════════════════════════════
# OBJECTIVE 3 — Center City Normalization
# ══════════════════════════════════════════════════════════════════════════
city_map = {
    "mumbai": "Mumbai", "mumabi": "Mumbai",
    "pune": "Pune",
    "bengaluru": "Bengaluru", "bangalore": "Bengaluru",
    "delhi": "Delhi", "new delhi": "Delhi",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad"
}
df["Center_City"] = df["Center_City"].str.lower().str.strip().map(
    lambda x: city_map.get(x, x.title()) if pd.notna(x) else x
)
print(f"\n[OBJ 3] City Normalization — done")
print(f"        Unique cities : {sorted(df['Center_City'].dropna().unique())}")

# ══════════════════════════════════════════════════════════════════════════
# OBJECTIVE 4 — Multi-Format Date Parsing
# ══════════════════════════════════════════════════════════════════════════
before = len(df)
df["Appointment_Date"] = pd.to_datetime(
    df["Appointment_Date"], format="mixed", dayfirst=True, errors="coerce"
)
df = df.dropna(subset=["Appointment_Date"])
print(f"\n[OBJ 4] Date Parsing")
print(f"        Rows dropped (unparseable dates) : {before - len(df)}")

# ══════════════════════════════════════════════════════════════════════════
# OBJECTIVE 5 — Numeric String Sanitization
# ══════════════════════════════════════════════════════════════════════════
# Word-based slot counts
word_num = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
            "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
df["Slots_Booked"] = df["Slots_Booked"].str.lower().str.strip().map(
    lambda x: str(word_num[x]) if pd.notna(x) and x in word_num else x
)
df["Slots_Booked"] = pd.to_numeric(df["Slots_Booked"], errors="coerce")

# Strip $ and , from Slot_Fee
df["Slot_Fee"] = df["Slot_Fee"].str.replace(r"[\$,]", "", regex=True)
df["Slot_Fee"] = pd.to_numeric(df["Slot_Fee"], errors="coerce")

# Strip ' days' suffix from Lead_Time_Days
df["Lead_Time_Days"] = df["Lead_Time_Days"].str.replace(r"\s*days?", "", regex=True, case=False)
df["Lead_Time_Days"] = pd.to_numeric(df["Lead_Time_Days"], errors="coerce")

print(f"\n[OBJ 5] Numeric Sanitization — done")

# ══════════════════════════════════════════════════════════════════════════
# OBJECTIVE 6 — Voucher Discount Normalization
# ══════════════════════════════════════════════════════════════════════════
def normalize_voucher(val):
    if pd.isna(val):
        return 0.0
    val = str(val).strip()
    if val.endswith("%"):
        try:
            v = float(val[:-1]) / 100
        except:
            return 0.0
    else:
        try:
            v = float(val)
        except:
            return 0.0
    # Whole numbers like 10, 15, 20 → rescale to 0.10, 0.15, 0.20
    if v > 1.0:
        v = v / 100
    if v < 0 or v > 0.80:
        return 0.0
    return round(v, 4)

df["Voucher_Discount"] = df["Voucher_Discount"].apply(normalize_voucher)
print(f"\n[OBJ 6] Voucher Discount Normalization — done")

# ══════════════════════════════════════════════════════════════════════════
# OBJECTIVE 7 — Domain-Driven Imputation
# ══════════════════════════════════════════════════════════════════════════
# Impute Center_Zone from Center_City
zone_map = {
    "Mumbai": "West", "Pune": "West",
    "Bengaluru": "South", "Hyderabad": "South",
    "Delhi": "North"
}
df["Center_Zone"] = df.apply(
    lambda r: zone_map.get(r["Center_City"], r["Center_Zone"])
    if pd.isna(r["Center_Zone"]) or str(r["Center_Zone"]).strip() == ""
    else r["Center_Zone"],
    axis=1
)

# Fill missing Member_ID with WALK-IN
df["Member_ID"] = df["Member_ID"].fillna("WALK-IN")
df.loc[df["Member_ID"].str.strip() == "", "Member_ID"] = "WALK-IN"

# Fill missing Membership_Tier with Standard
df["Membership_Tier"] = df["Membership_Tier"].fillna("Standard")
df.loc[df["Membership_Tier"].str.strip() == "", "Membership_Tier"] = "Standard"

# Replace Slot_Fee <= 0 with NaN, then impute by Package_Code median
df["Slot_Fee"] = df["Slot_Fee"].where(df["Slot_Fee"] > 0, np.nan)
pkg_fee_median = df.groupby("Package_Code")["Slot_Fee"].transform("median")
df["Slot_Fee"] = df["Slot_Fee"].fillna(pkg_fee_median)
# Fill remaining NaN with overall median
df["Slot_Fee"] = df["Slot_Fee"].fillna(df["Slot_Fee"].median())

print(f"\n[OBJ 7] Domain-Driven Imputation — done")

# ══════════════════════════════════════════════════════════════════════════
# OBJECTIVE 8 — Slots & Lead-Time Outlier Handling
# ══════════════════════════════════════════════════════════════════════════
before = len(df)
df = df[(df["Slots_Booked"] > 0) & (df["Slots_Booked"] <= 100)]
df["Slots_Booked"] = df["Slots_Booked"].astype(int)
print(f"\n[OBJ 8] Slots & Lead-Time Outlier Handling")
print(f"        Rows removed (invalid Slots_Booked) : {before - len(df)}")

# Replace negative Lead_Time_Days with NaN, impute with median
df["Lead_Time_Days"] = df["Lead_Time_Days"].where(df["Lead_Time_Days"] >= 0, np.nan)
lead_median = int(df["Lead_Time_Days"].median())
df["Lead_Time_Days"] = df["Lead_Time_Days"].fillna(lead_median).astype(int)

# ══════════════════════════════════════════════════════════════════════════
# OBJECTIVE 9 — Experience Rating Validation & Imputation
# ══════════════════════════════════════════════════════════════════════════
df["Experience_Rating"] = pd.to_numeric(df["Experience_Rating"], errors="coerce")
df["Experience_Rating"] = df["Experience_Rating"].where(
    (df["Experience_Rating"] >= 1.0) & (df["Experience_Rating"] <= 5.0), np.nan
)
# Impute with median per Service_Category
rating_median = df.groupby("Service_Category")["Experience_Rating"].transform(
    lambda x: round(x.median(), 1)
)
df["Experience_Rating"] = df["Experience_Rating"].fillna(rating_median)
df["Experience_Rating"] = df["Experience_Rating"].fillna(round(df["Experience_Rating"].median(), 1))
print(f"\n[OBJ 9] Experience Rating Validation & Imputation — done")

# ══════════════════════════════════════════════════════════════════════════
# OBJECTIVE 10 — Feature Engineering & Export
# ══════════════════════════════════════════════════════════════════════════
df["Gross_Booking_Value"] = (df["Slots_Booked"] * df["Slot_Fee"]).round(2)
df["Net_Booking_Value"] = (df["Gross_Booking_Value"] * (1 - df["Voucher_Discount"])).round(2)
df["Booking_Month"] = df["Appointment_Date"].dt.to_period("M").astype(str)
df["Booking_DayOfWeek"] = df["Appointment_Date"].dt.day_name()

# Verify zero nulls
null_counts = df.isnull().sum()
remaining_nulls = null_counts[null_counts > 0]

print(f"\n[OBJ 10] Feature Engineering — done")
if len(remaining_nulls) == 0:
    print(f"         ✓ Zero null values remaining")
else:
    print(f"         Remaining nulls:\n{remaining_nulls}")

# Export
df.to_csv(OUT_PATH, index=False)

print(f"\n{'='*60}")
print(f"  CLEANING SUMMARY")
print(f"{'='*60}")
print(f"  Initial rows  : {initial_rows}")
print(f"  Final rows    : {len(df)}")
print(f"  Rows dropped  : {initial_rows - len(df)}")
print(f"  Columns       : {len(df.columns)}")
print(f"  Output saved  : {OUT_PATH}")
print(f"{'='*60}\n")
