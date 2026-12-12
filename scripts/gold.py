"""
Gold layer - business analysis / centre KPIs.

Reads  : data/silver_data.csv
Writes : reports/gold_*.csv

Usage:
    python scripts/gold.py                 # whole chain (default: ALL)
    python scripts/gold.py --city ALL
    python scripts/gold.py --city Pune     # one city only
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
SILVER_PATH = ROOT / "data" / "silver_data.csv"
REPORTS = ROOT / "reports"

CITIES = ["Mumbai", "Pune", "Bengaluru", "Delhi", "Hyderabad"]
CITY_ALIASES = {c.lower(): c for c in CITIES} | {"bangalore": "Bengaluru", "new delhi": "Delhi", "hyd": "Hyderabad"}
DAY_ORDER = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
LEAD_ORDER = ["Same-Day", "Short (1–3 days)", "Standard (4–7 days)", "Advance (>7 days)"]
VOUCHER_ORDER = ["0% (Full Price)", "1%–10% (Low)", "11%–20% (Medium)", ">20% (Deep)"]
TIER_ORDER = ["Standard", "Silver", "Gold", "Platinum", "WALK-IN"]
STATUS_ORDER = ["Attended", "Cancelled", "No-Show", "Rescheduled"]
MONTHS = [f"2025-{m:02d}" for m in range(1, 13)]

pd.set_option("display.width", 200)
pd.set_option("display.max_columns", 30)


def parse_args():
    p = argparse.ArgumentParser(description="City Pulse Booking - gold layer KPIs")
    p.add_argument("--city", default="ALL",
                   help="ALL (default) or one of: " + ", ".join(CITIES))
    args = p.parse_args()
    key = args.city.strip().lower()
    if key == "all":
        return "ALL"
    if key not in CITY_ALIASES:
        p.error(f"Unknown city '{args.city}'. Choose ALL or one of: {', '.join(CITIES)}")
    return CITY_ALIASES[key]


def show(title, table, filename, index=False, fmt=None):
    """Print a titled table and export it to reports/<filename>."""
    print(f"\n{'-' * 78}\n{title}\n{'-' * 78}")
    print(table.to_string(index=index, float_format=fmt or (lambda x: f"{x:,.2f}")))
    table.to_csv(REPORTS / filename, index=index)


def abv(net, count):
    return net / count if count else 0.0


def main():
    city = parse_args()
    REPORTS.mkdir(exist_ok=True)
    full = pd.read_csv(SILVER_PATH)
    df_all = full if city == "ALL" else full[full["Center_City"] == city].copy()
    att = df_all[df_all["Booking_Status"] == "Attended"].copy()
    chain_att_net = full.loc[full["Booking_Status"] == "Attended", "Net_Revenue"].sum()

    print("=" * 78)
    print(f"GOLD LAYER - CENTER KPIs   |   scope: {city}   |   "
          f"{len(df_all):,} bookings, {len(att):,} attended")
    print("=" * 78)
    if att.empty:
        raise SystemExit("No attended bookings in scope.")

    # 1. Executive topline KPIs --------------------------------------------
    topline = pd.DataFrame({
        "Metric": ["Scope", "Total Attended Bookings", "Total Slots Booked", "Gross Revenue",
                   "Total Voucher Discount", "Net Revenue", "Average Booking Value (ABV)"],
        "Value": [city, len(att), att["Slots_Booked"].sum(), att["Gross_Revenue"].sum(),
                  att["Voucher_Amount"].sum(), att["Net_Revenue"].sum(), att["Net_Revenue"].mean()],
    })
    show("1. EXECUTIVE BOOKING TOPLINE KPIs (attended bookings)", topline,
         "gold_topline_kpis.csv",
         fmt=lambda x: f"{x:,.2f}")

    # 2. City & zone leaderboard ------------------------------------------
    lb = (att.groupby(["Center_Zone", "Center_City"])
             .agg(Net_Revenue=("Net_Revenue", "sum"), Booking_Count=("Booking_ID", "count"))
             .reset_index())
    lb["ABV"] = lb["Net_Revenue"] / lb["Booking_Count"]
    lb["Revenue_Share_Pct"] = lb["Net_Revenue"] / chain_att_net * 100
    lb = lb.sort_values("Net_Revenue", ascending=False).reset_index(drop=True)
    lb.insert(0, "Rank", lb.index + 1)
    show("2. CITY & ZONE REVENUE LEADERBOARD (share = % of total chain net revenue)",
         lb, "gold_city_leaderboard.csv")

    # 3. Service category & top-5 packages --------------------------------
    svc = (att.groupby("Service_Category")
              .agg(Net_Revenue=("Net_Revenue", "sum"), Slots_Booked=("Slots_Booked", "sum"),
                   Avg_Voucher_Discount_Pct=("Voucher_Discount", lambda s: s.mean() * 100))
              .sort_values("Net_Revenue", ascending=False).reset_index())
    show("3a. SERVICE CATEGORY PERFORMANCE", svc, "gold_service_performance.csv")
    top5 = (att.groupby(["Package_Code", "Service_Category"])
               .agg(Net_Revenue=("Net_Revenue", "sum"), Booking_Count=("Booking_ID", "count"),
                    Slots_Booked=("Slots_Booked", "sum"))
               .sort_values("Net_Revenue", ascending=False).head(5).reset_index())
    show("3b. TOP 5 PACKAGES BY NET REVENUE", top5, "gold_top5_packages.csv")

    # 4. Monthly trend & MoM growth ---------------------------------------
    monthly = (att.groupby("Appointment_Month")
                  .agg(Net_Revenue=("Net_Revenue", "sum"), Booking_Count=("Booking_ID", "count"))
                  .reindex(MONTHS).fillna(0))
    monthly["MoM_Growth_Pct"] = (monthly["Net_Revenue"].pct_change()
                                 .replace([np.inf, -np.inf], np.nan) * 100)
    monthly = monthly.rename_axis("Appointment_Month").reset_index()
    show("4. MONTHLY BOOKING TREND & MoM GROWTH", monthly, "gold_monthly_trend.csv")

    # 5. Day-of-week & lead-time performance ------------------------------
    def perf(group_col, order, name):
        t = (att.groupby(group_col)
                .agg(Net_Revenue=("Net_Revenue", "sum"), Booking_Count=("Booking_ID", "count"))
                .reindex(order).fillna(0))
        t["ABV"] = t["Net_Revenue"] / t["Booking_Count"].replace(0, np.nan)
        return t.rename_axis(name).reset_index()
    dow = perf("Appointment_DayOfWeek", DAY_ORDER, "Appointment_DayOfWeek")
    lead = perf("Lead_Time_Bucket", LEAD_ORDER, "Lead_Time_Bucket")
    show("5a. DAY-OF-WEEK PERFORMANCE", dow, "gold_day_of_week.csv")
    show("5b. LEAD-TIME BUCKET PERFORMANCE", lead, "gold_lead_time.csv")

    # 6. Membership tier revenue & attendance -----------------------------
    df_all["Tier_Group"] = np.where(df_all["Is_Walk_In"], "WALK-IN", df_all["Membership_Tier"])
    att["Tier_Group"] = np.where(att["Is_Walk_In"], "WALK-IN", att["Membership_Tier"])
    total_by_tier = df_all.groupby("Tier_Group")["Booking_ID"].count()
    tier = (att.groupby("Tier_Group")
               .agg(Attended_Bookings=("Booking_ID", "count"), Net_Revenue=("Net_Revenue", "sum"))
               .reindex(TIER_ORDER).fillna(0))
    tier["ABV"] = tier["Net_Revenue"] / tier["Attended_Bookings"].replace(0, np.nan)
    tier["Total_Bookings"] = total_by_tier.reindex(TIER_ORDER).fillna(0)
    tier["Attendance_Rate_Pct"] = tier["Attended_Bookings"] / tier["Total_Bookings"].replace(0, np.nan) * 100
    tier = tier.rename_axis("Membership_Tier").reset_index()
    show("6. MEMBERSHIP TIER REVENUE & ATTENDANCE (WALK-IN = no member account)",
         tier, "gold_membership_tier.csv")

    # 7. Booking status & revenue-loss audit ------------------------------
    status = (df_all["Booking_Status"].value_counts().reindex(STATUS_ORDER).fillna(0)
              .rename("Bookings").to_frame())
    status["Share_Pct"] = status["Bookings"] / status["Bookings"].sum() * 100
    status["Bookings"] = status["Bookings"].astype(int)
    status = status.rename_axis("Booking_Status").reset_index()
    show("7a. BOOKING STATUS BREAKDOWN (overall)", status, "gold_status_overall.csv")

    by_svc = (pd.crosstab(df_all["Service_Category"], df_all["Booking_Status"], normalize="index")
                .reindex(columns=STATUS_ORDER, fill_value=0) * 100)
    by_svc = by_svc.round(2).reset_index()
    show("7b. BOOKING STATUS BREAKDOWN BY SERVICE CATEGORY (% of bookings)", by_svc,
         "gold_status_by_service.csv")

    lost = (df_all[df_all["Booking_Status"].isin(["Cancelled", "No-Show"])]
            .groupby("Booking_Status")
            .agg(Bookings=("Booking_ID", "count"), Gross_Revenue_Lost=("Revenue_Lost", "sum"))
            .reindex(["Cancelled", "No-Show"]).fillna(0))
    lost.loc["Total"] = lost.sum()
    lost["Bookings"] = lost["Bookings"].astype(int)
    lost["Pct_of_Total_Gross_Revenue"] = lost["Gross_Revenue_Lost"] / df_all["Gross_Revenue"].sum() * 100
    lost = lost.rename_axis("Booking_Status").reset_index()
    show("7c. GROSS REVENUE LOST TO CANCELLATIONS & NO-SHOWS", lost, "gold_revenue_loss.csv")

    # 8. Lead time vs experience rating -----------------------------------
    corr = att["Lead_Time_Days"].corr(att["Experience_Rating"])
    print(f"\nPearson correlation (Lead_Time_Days vs Experience_Rating, attended): {corr:.4f}")
    lt_rating = (att.groupby("Lead_Time_Bucket")
                    .agg(Mean_Experience_Rating=("Experience_Rating", "mean"),
                         Booking_Count=("Booking_ID", "count"))
                    .reindex(LEAD_ORDER).rename_axis("Lead_Time_Bucket").reset_index())
    lt_rating["Pearson_Correlation_All"] = round(corr, 4)
    show("8. LEAD TIME vs EXPERIENCE RATING", lt_rating, "gold_leadtime_rating.csv",
         fmt=lambda x: f"{x:,.3f}")

    # 9. Voucher tier elasticity ------------------------------------------
    vt = (att.groupby("Voucher_Tier")
             .agg(Bookings=("Booking_ID", "count"), Avg_Slots_per_Booking=("Slots_Booked", "mean"),
                  Avg_Net_Revenue_per_Booking=("Net_Revenue", "mean"))
             .reindex(VOUCHER_ORDER).rename_axis("Voucher_Tier").reset_index())
    show("9. VOUCHER DISCOUNT TIER ELASTICITY", vt, "gold_voucher_elasticity.csv")

    # 10. Payment mode adoption & city cross-tab --------------------------
    pay = (att.groupby("Payment_Mode")
              .agg(Booking_Count=("Booking_ID", "count"), Net_Revenue=("Net_Revenue", "sum"))
              .sort_values("Net_Revenue", ascending=False))
    pay["Revenue_Share_Pct"] = pay["Net_Revenue"] / pay["Net_Revenue"].sum() * 100
    pay["ABV"] = pay["Net_Revenue"] / pay["Booking_Count"]
    pay = pay.reset_index()
    show("10a. PAYMENT MODE ADOPTION", pay, "gold_payment_mode.csv")
    xt = (pd.crosstab(att["Center_City"], att["Payment_Mode"], normalize="index") * 100).round(2)
    xt = xt.reindex([c for c in CITIES if c in xt.index])
    show("10b. PAYMENT MODE SHARE (%) BY CITY", xt, "gold_payment_by_city.csv", index=True)

    print(f"\nSaved gold summaries -> {REPORTS.relative_to(ROOT)}/gold_*.csv  (scope: {city})")


if __name__ == "__main__":
    main()
