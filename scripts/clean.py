"""
City Pulse Booking — Data Cleaning Pipeline
clean.py: Reads raw_data.csv, applies 10 cleaning objectives,
          exports data/cleaned_booking_data.csv
"""

import pandas as pd
import numpy as np
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_FILE = BASE_DIR / "data" / "raw_data.csv"
OUTPUT_FILE = BASE_DIR / "data" / "cleaned_booking_data.csv"


def clean_data():
    df = pd.read_csv(DATA_FILE, dtype=str)
    start_rows = len(df)

    # 1. Remove exact duplicates and duplicate Booking IDs.
    df = df.drop_duplicates()
    df = df.drop_duplicates(subset="Booking_ID", keep="first")

    # 2. Remove extra spaces and standardize text columns.
    text_columns = df.select_dtypes(include="object").columns
    for column in text_columns:
        df[column] = df[column].str.strip()

    for column in ["Membership_Tier", "Service_Category"]:
        df[column] = df[column].str.title()

    status_map = {
        "attended": "Attended", "no-show": "No-Show", "noshow": "No-Show",
        "no show": "No-Show", "cancelled": "Cancelled", "canceled": "Cancelled",
        "rescheduled": "Rescheduled"
    }
    df["Booking_Status"] = df["Booking_Status"].str.lower().map(
        lambda x: status_map.get(x, x.title()) if pd.notna(x) else x
    )

    df["Payment_Mode"] = df["Payment_Mode"].str.lower()
    payment_map = {
        "cc": "Credit Card", "credit card": "Credit Card",
        "dc": "Debit Card", "debit card": "Debit Card",
        "wallet": "Digital Wallet", "digital wallet": "Digital Wallet",
        "venue": "Pay at Venue", "pay at venue": "Pay at Venue",
        "upi": "UPI"
    }
    df["Payment_Mode"] = df["Payment_Mode"].map(payment_map).fillna("Unknown")

    # 3. Standardize city names.
    city_map = {
        "mumbai": "Mumbai", "mumabi": "Mumbai",
        "pune": "Pune",
        "bengaluru": "Bengaluru", "bangalore": "Bengaluru",
        "delhi": "Delhi", "new delhi": "Delhi",
        "hyderabad": "Hyderabad", "hyd": "Hyderabad"
    }
    df["Center_City"] = df["Center_City"].str.strip().str.lower().map(city_map)

    # 4. Parse mixed date formats and remove invalid/missing dates.
    df["Appointment_Date"] = pd.to_datetime(
        df["Appointment_Date"], format="mixed", dayfirst=True, errors="coerce"
    )
    df = df.dropna(subset=["Appointment_Date"])

    # 5. Convert numeric text into numbers.
    word_num = {"one": "1", "two": "2", "three": "3", "four": "4",
                "five": "5", "six": "6", "seven": "7", "eight": "8"}
    df["Slots_Booked"] = df["Slots_Booked"].str.lower().replace(word_num)
    df["Slots_Booked"] = pd.to_numeric(df["Slots_Booked"], errors="coerce")

    df["Slot_Fee"] = (
        df["Slot_Fee"].astype(str)
        .str.replace("$", "", regex=False)
        .str.replace(",", "", regex=False)
    )
    df["Slot_Fee"] = pd.to_numeric(df["Slot_Fee"], errors="coerce")

    df["Lead_Time_Days"] = (
        df["Lead_Time_Days"].astype(str)
        .str.replace(r"\s*days?", "", regex=True, case=False)
    )
    df["Lead_Time_Days"] = pd.to_numeric(df["Lead_Time_Days"], errors="coerce")

    # 6. Convert voucher discounts to decimals and validate the range.
    def fix_discount(value):
        if pd.isna(value):
            return 0.0
        value = str(value).strip()
        if value.endswith("%"):
            value = float(value.replace("%", "")) / 100
        else:
            value = float(value)
            if value > 1:
                value = value / 100
        if value < 0 or value > 0.80:
            return 0.0
        return round(value, 4)

    df["Voucher_Discount"] = df["Voucher_Discount"].apply(fix_discount)

    # 7. Fill missing zone/member/tier and slot fee values.
    zone_map = {
        "Mumbai": "West", "Pune": "West",
        "Bengaluru": "South", "Hyderabad": "South",
        "Delhi": "North"
    }
    df["Center_Zone"] = df["Center_Zone"].fillna(
        df["Center_City"].map(zone_map)
    )
    df["Member_ID"] = df["Member_ID"].fillna("WALK-IN")
    df.loc[df["Member_ID"].str.strip() == "", "Member_ID"] = "WALK-IN"
    df["Membership_Tier"] = df["Membership_Tier"].fillna("Standard")

    df.loc[df["Slot_Fee"].astype(float, errors="ignore") <= 0, "Slot_Fee"] = np.nan
    df["Slot_Fee"] = pd.to_numeric(df["Slot_Fee"], errors="coerce")
    pkg_medians = df.groupby("Package_Code")["Slot_Fee"].transform("median")
    df["Slot_Fee"] = df["Slot_Fee"].fillna(pkg_medians)
    df["Slot_Fee"] = df["Slot_Fee"].fillna(df["Slot_Fee"].median())

    # 8. Remove invalid slot counts and fill invalid lead times.
    df = df[(df["Slots_Booked"] > 0) & (df["Slots_Booked"] <= 100)]
    df["Slots_Booked"] = df["Slots_Booked"].astype(int)

    df.loc[df["Lead_Time_Days"] < 0, "Lead_Time_Days"] = np.nan
    df["Lead_Time_Days"] = df["Lead_Time_Days"].fillna(
        df["Lead_Time_Days"].median()
    ).round().astype(int)

    # 9. Validate ratings and fill missing ratings by service category median.
    df["Experience_Rating"] = pd.to_numeric(df["Experience_Rating"], errors="coerce")
    df.loc[
        (df["Experience_Rating"] < 1.0) | (df["Experience_Rating"] > 5.0),
        "Experience_Rating"
    ] = np.nan
    category_medians = df.groupby("Service_Category")["Experience_Rating"].transform("median")
    df["Experience_Rating"] = df["Experience_Rating"].fillna(category_medians)
    df["Experience_Rating"] = df["Experience_Rating"].fillna(
        df["Experience_Rating"].median()
    ).round(1)

    # Fill any remaining categorical gaps.
    df["Center_Zone"] = df["Center_Zone"].fillna("Unknown")
    df["Center_City"] = df["Center_City"].fillna("Unknown")
    df["Membership_Tier"] = df["Membership_Tier"].fillna("Standard")

    # 10. Create booking value and date features.
    df["Gross_Booking_Value"] = (df["Slots_Booked"] * df["Slot_Fee"]).round(2)
    df["Net_Booking_Value"] = (df["Gross_Booking_Value"] * (1 - df["Voucher_Discount"])).round(2)
    df["Booking_Month"] = df["Appointment_Date"].dt.strftime("%Y-%m")
    df["Booking_DayOfWeek"] = df["Appointment_Date"].dt.day_name()

    # Ensure the final dataset contains no missing values.
    assert df.isna().sum().sum() == 0, "There are still missing values."

    df.to_csv(OUTPUT_FILE, index=False)

    print("CLEANING COMPLETED")
    print("------------------")
    print(f"Starting rows    : {start_rows}")
    print(f"Rows after cleaning : {len(df)}")
    print(f"Rows removed     : {start_rows - len(df)}")
    print(f"Remaining nulls  : {df.isna().sum().sum()}")
    print(f"Saved to         : {OUTPUT_FILE}")


if __name__ == "__main__":
    clean_data()