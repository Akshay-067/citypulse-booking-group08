"""
Silver layer - data enrichment.

Reads  : data/bronze_data.csv
Writes : data/silver_data.csv

Implements the 7 enrichment objectives from the capstone brief.
"""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
BRONZE_PATH = ROOT / "data" / "bronze_data.csv"
SILVER_PATH = ROOT / "data" / "silver_data.csv"

MONEY_COLS = ["Slot_Fee", "Gross_Revenue", "Net_Revenue", "Voucher_Amount", "Revenue_Lost"]


def voucher_tier(discount):
    d = round(discount, 4)
    if d == 0:
        return "0% (Full Price)"
    if d <= 0.10:
        return "1%–10% (Low)"
    if d <= 0.20:
        return "11%–20% (Medium)"
    return ">20% (Deep)"


def lead_bucket(days):
    if days == 0:
        return "Same-Day"
    if days <= 3:
        return "Short (1–3 days)"
    if days <= 7:
        return "Standard (4–7 days)"
    return "Advance (>7 days)"


def main():
    print("=" * 70)
    print("SILVER LAYER - DATA ENRICHMENT")
    print("=" * 70)
    df = pd.read_csv(BRONZE_PATH, parse_dates=["Appointment_Date"])
    print(f"Loaded {BRONZE_PATH.relative_to(ROOT)}: {df.shape}")

    # 1. Revenue features
    df["Gross_Revenue"] = df["Slots_Booked"] * df["Slot_Fee"]
    df["Net_Revenue"] = df["Gross_Revenue"] * (1 - df["Voucher_Discount"])
    df["Voucher_Amount"] = df["Gross_Revenue"] - df["Net_Revenue"]

    # 2. Calendar features
    df["Appointment_Month"] = df["Appointment_Date"].dt.strftime("%Y-%m")
    df["Appointment_DayOfWeek"] = df["Appointment_Date"].dt.day_name()
    df["Is_Weekend"] = df["Appointment_DayOfWeek"].isin(["Saturday", "Sunday"])

    # 3. Voucher tier
    df["Voucher_Tier"] = df["Voucher_Discount"].map(voucher_tier)

    # 4. Lead-time bucket
    df["Lead_Time_Bucket"] = df["Lead_Time_Days"].map(lead_bucket)

    # 5. Walk-in flag
    df["Is_Walk_In"] = df["Member_ID"].eq("WALK-IN")

    # 6. Revenue lost to cancellations / no-shows
    df["Revenue_Lost"] = np.where(
        df["Booking_Status"].isin(["Cancelled", "No-Show"]), df["Gross_Revenue"], 0.0
    )

    # 7. Verification & export
    df[MONEY_COLS] = df[MONEY_COLS].round(2)
    df["Appointment_Date"] = df["Appointment_Date"].dt.strftime("%Y-%m-%d")
    assert df.isna().sum().sum() == 0, "Null values found in silver layer"

    print("\nFinal columns:")
    for i, col in enumerate(df.columns, 1):
        print(f"  {i:>2}. {col}")
    print(f"\nFinal shape: {df.shape}")
    df.to_csv(SILVER_PATH, index=False)
    print(f"Saved -> {SILVER_PATH.relative_to(ROOT)}")
    print("=" * 70)


if __name__ == "__main__":
    main()