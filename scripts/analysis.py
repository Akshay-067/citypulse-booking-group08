"""
City Pulse Booking — Business Analysis Pipeline
analysis.py: Reads cleaned_booking_data.csv, runs 10 analytical objectives,
             prints formatted tables, exports data/booking_summary_report.csv
Usage: python scripts/analysis.py --status Attended
"""

import pandas as pd
import numpy as np
import argparse
import os

# ── CLI ────────────────────────────────────────────────────────────────────
parser = argparse.ArgumentParser(description="City Pulse Booking Analytics")
parser.add_argument("--status", type=str, default="Attended",
                    help="Booking status to filter on (default: Attended)")
args = parser.parse_args()
STATUS = args.status

# ── Paths ──────────────────────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLEAN_PATH = os.path.join(BASE_DIR, "data", "cleaned_booking_data.csv")
OUT_PATH   = os.path.join(BASE_DIR, "data", "booking_summary_report.csv")

# ── Load ───────────────────────────────────────────────────────────────────
df = pd.read_csv(CLEAN_PATH, parse_dates=["Appointment_Date"])
df_att = df[df["Booking_Status"] == STATUS].copy()

pd.set_option("display.float_format", "{:,.2f}".format)
pd.set_option("display.max_columns", 20)
pd.set_option("display.width", 120)

print(f"\n{'='*70}")
print(f"  CITY PULSE BOOKING — BUSINESS ANALYTICS  |  Status Filter: {STATUS}")
print(f"{'='*70}")

# Summary collector for final CSV export
summary_frames = {}

# ══════════════════════════════════════════════════════════════════════════
# OBJ 1 — Executive Booking Topline KPIs
# ══════════════════════════════════════════════════════════════════════════
total_bookings   = len(df_att)
total_slots      = df_att["Slots_Booked"].sum()
gross_bv         = df_att["Gross_Booking_Value"].sum()
total_discount   = (df_att["Gross_Booking_Value"] * df_att["Voucher_Discount"]).sum()
net_bv           = df_att["Net_Booking_Value"].sum()
abv              = net_bv / total_bookings if total_bookings else 0

kpi = pd.DataFrame({
    "KPI": ["Total Attended Bookings", "Total Slots Booked",
            "Gross Booking Value ($)", "Total Voucher Discount ($)",
            "Net Booking Value ($)", "Average Booking Value ($)"],
    "Value": [total_bookings, total_slots,
              round(gross_bv, 2), round(total_discount, 2),
              round(net_bv, 2), round(abv, 2)]
})
print(f"\n{'─'*70}")
print(f" OBJ 1 ▸ Executive Booking Topline KPIs")
print(f"{'─'*70}")
print(kpi.to_string(index=False))
summary_frames["KPIs"] = kpi

# ══════════════════════════════════════════════════════════════════════════
# OBJ 2 — City & Zone Revenue Leaderboard
# ══════════════════════════════════════════════════════════════════════════
city_grp = df_att.groupby(["Center_Zone", "Center_City"]).agg(
    Booking_Count=("Booking_ID", "count"),
    Net_Booking_Value=("Net_Booking_Value", "sum"),
    ABV=("Net_Booking_Value", "mean")
).reset_index()
city_grp["Revenue_Share_%"] = (city_grp["Net_Booking_Value"] / net_bv * 100).round(2)
city_grp["Net_Booking_Value"] = city_grp["Net_Booking_Value"].round(2)
city_grp["ABV"] = city_grp["ABV"].round(2)
city_grp = city_grp.sort_values("Net_Booking_Value", ascending=False).reset_index(drop=True)
print(f"\n{'─'*70}")
print(f" OBJ 2 ▸ City & Zone Revenue Leaderboard")
print(f"{'─'*70}")
print(city_grp.to_string(index=False))
summary_frames["City_Revenue"] = city_grp

# ══════════════════════════════════════════════════════════════════════════
# OBJ 3 — Service Category & Top 5 Package Performance
# ══════════════════════════════════════════════════════════════════════════
svc_grp = df_att.groupby("Service_Category").agg(
    Net_Booking_Value=("Net_Booking_Value", "sum"),
    Slots_Booked=("Slots_Booked", "sum"),
    Avg_Voucher_Discount_pct=("Voucher_Discount", lambda x: round(x.mean() * 100, 2))
).reset_index().sort_values("Net_Booking_Value", ascending=False)
svc_grp["Net_Booking_Value"] = svc_grp["Net_Booking_Value"].round(2)

top5_pkg = df_att.groupby("Package_Code")["Net_Booking_Value"].sum()\
    .nlargest(5).reset_index()
top5_pkg.columns = ["Package_Code", "Net_Booking_Value"]
top5_pkg["Net_Booking_Value"] = top5_pkg["Net_Booking_Value"].round(2)

print(f"\n{'─'*70}")
print(f" OBJ 3 ▸ Service Category Performance")
print(f"{'─'*70}")
print(svc_grp.to_string(index=False))
print(f"\n Top 5 Packages by Net Booking Value:")
print(top5_pkg.to_string(index=False))
summary_frames["Service_Category"] = svc_grp
summary_frames["Top5_Packages"] = top5_pkg

# ══════════════════════════════════════════════════════════════════════════
# OBJ 4 — Monthly Booking Revenue & MoM Growth
# ══════════════════════════════════════════════════════════════════════════
monthly = df_att.groupby("Booking_Month").agg(
    Booking_Count=("Booking_ID", "count"),
    Net_Booking_Value=("Net_Booking_Value", "sum")
).reset_index().sort_values("Booking_Month")
monthly["Net_Booking_Value"] = monthly["Net_Booking_Value"].round(2)
monthly["MoM_Growth_%"] = monthly["Net_Booking_Value"].pct_change().mul(100).round(2)
print(f"\n{'─'*70}")
print(f" OBJ 4 ▸ Monthly Revenue & MoM Growth")
print(f"{'─'*70}")
print(monthly.to_string(index=False))
summary_frames["Monthly_Revenue"] = monthly

# ══════════════════════════════════════════════════════════════════════════
# OBJ 5 — Day-of-Week Slot Demand & Weekend Split
# ══════════════════════════════════════════════════════════════════════════
day_order = ["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"]
dow = df_att.groupby("Booking_DayOfWeek").agg(
    Booking_Count=("Booking_ID", "count"),
    Total_Slots=("Slots_Booked", "sum"),
    Net_Booking_Value=("Net_Booking_Value", "sum")
).reindex(day_order).reset_index()
dow["Net_Booking_Value"] = dow["Net_Booking_Value"].round(2)

weekend_days = ["Saturday", "Sunday"]
dow["Type"] = dow["Booking_DayOfWeek"].apply(
    lambda x: "Weekend" if x in weekend_days else "Weekday"
)
wk_split = dow.groupby("Type").agg(
    Booking_Count=("Booking_Count", "sum"),
    Total_Slots=("Total_Slots", "sum"),
    Net_Booking_Value=("Net_Booking_Value", "sum")
).reset_index()
wk_split["Net_Booking_Value"] = wk_split["Net_Booking_Value"].round(2)

print(f"\n{'─'*70}")
print(f" OBJ 5 ▸ Day-of-Week Demand")
print(f"{'─'*70}")
print(dow[["Booking_DayOfWeek","Booking_Count","Total_Slots","Net_Booking_Value"]].to_string(index=False))
print(f"\n Weekend vs Weekday Split:")
print(wk_split.to_string(index=False))
summary_frames["DayOfWeek"] = dow

# ══════════════════════════════════════════════════════════════════════════
# OBJ 6 — Membership Tier Value & Repeat Booking Rate
# ══════════════════════════════════════════════════════════════════════════
tier_grp = df_att.groupby("Membership_Tier").agg(
    Total_Net_BV=("Net_Booking_Value", "sum"),
    ABV=("Net_Booking_Value", "mean"),
    Avg_Voucher_Discount_pct=("Voucher_Discount", lambda x: round(x.mean() * 100, 2))
).reset_index()
tier_grp["Total_Net_BV"] = tier_grp["Total_Net_BV"].round(2)
tier_grp["ABV"] = tier_grp["ABV"].round(2)

# Repeat booking rate: members (non-WALK-IN) with > 1 attended booking
members = df_att[df_att["Member_ID"] != "WALK-IN"]
member_counts = members.groupby(["Membership_Tier", "Member_ID"]).size().reset_index(name="cnt")
repeat = member_counts[member_counts["cnt"] > 1].groupby("Membership_Tier")["Member_ID"].count()
total_members = member_counts.groupby("Membership_Tier")["Member_ID"].count()
repeat_rate = (repeat / total_members * 100).round(2).reset_index()
repeat_rate.columns = ["Membership_Tier", "Repeat_Rate_%"]
tier_grp = tier_grp.merge(repeat_rate, on="Membership_Tier", how="left")
tier_grp["Repeat_Rate_%"] = tier_grp["Repeat_Rate_%"].fillna(0)

print(f"\n{'─'*70}")
print(f" OBJ 6 ▸ Membership Tier Value & Repeat Booking Rate")
print(f"{'─'*70}")
print(tier_grp.to_string(index=False))
summary_frames["Membership_Tier"] = tier_grp

# ══════════════════════════════════════════════════════════════════════════
# OBJ 7 — Booking Status & No-Show/Cancellation Leakage Audit
# ══════════════════════════════════════════════════════════════════════════
status_dist = df.groupby("Booking_Status").agg(
    Count=("Booking_ID", "count"),
    Gross_BV=("Gross_Booking_Value", "sum")
).reset_index()
status_dist["Count_%"] = (status_dist["Count"] / len(df) * 100).round(2)
status_dist["Gross_BV"] = status_dist["Gross_BV"].round(2)

# Leakage from No-Show + Cancelled
leakage = status_dist[status_dist["Booking_Status"].isin(["No-Show", "Cancelled"])]["Gross_BV"].sum()

svc_status = df.groupby(["Service_Category", "Booking_Status"]).size()\
    .unstack(fill_value=0).reset_index()

print(f"\n{'─'*70}")
print(f" OBJ 7 ▸ Booking Status & Leakage Audit")
print(f"{'─'*70}")
print(status_dist.to_string(index=False))
print(f"\n  Total Gross BV lost to No-Show + Cancelled: ${leakage:,.2f}")
print(f"\n  Status by Service Category:")
print(svc_status.to_string(index=False))
summary_frames["Status_Distribution"] = status_dist

# ══════════════════════════════════════════════════════════════════════════
# OBJ 8 — Lead Time vs Experience Rating & No-Show Rate
# ══════════════════════════════════════════════════════════════════════════
corr = df["Lead_Time_Days"].corr(df["Experience_Rating"])

def lead_bucket(d):
    if d == 0:   return "Same-Day (0d)"
    elif d <= 3: return "1-3 Days"
    elif d <= 7: return "4-7 Days"
    elif d <= 14:return "8-14 Days"
    else:        return "15+ Days"

df["Lead_Bucket"] = df["Lead_Time_Days"].apply(lead_bucket)
lead_grp = df.groupby("Lead_Bucket").agg(
    Avg_Rating=("Experience_Rating", lambda x: round(x.mean(), 2)),
    NoShow_Rate_pct=("Booking_Status", lambda x: round((x == "No-Show").mean() * 100, 2))
).reindex(["Same-Day (0d)","1-3 Days","4-7 Days","8-14 Days","15+ Days"]).reset_index()

print(f"\n{'─'*70}")
print(f" OBJ 8 ▸ Lead Time vs Rating & No-Show Rate")
print(f"{'─'*70}")
print(f"  Pearson Correlation (Lead_Time_Days vs Experience_Rating): {corr:.4f}")
print(f"\n  Lead Time Buckets:")
print(lead_grp.to_string(index=False))
summary_frames["Lead_Time_Analysis"] = lead_grp

# ══════════════════════════════════════════════════════════════════════════
# OBJ 9 — Voucher Discount Tier Elasticity
# ══════════════════════════════════════════════════════════════════════════
def voucher_tier(v):
    if v == 0:        return "0% (Full Price)"
    elif v <= 0.10:   return "1%-10% (Low)"
    elif v <= 0.20:   return "11%-20% (Medium)"
    else:             return ">20% (Deep)"

df_att["Voucher_Tier"] = df_att["Voucher_Discount"].apply(voucher_tier)
tier_order = ["0% (Full Price)", "1%-10% (Low)", "11%-20% (Medium)", ">20% (Deep)"]
vt = df_att.groupby("Voucher_Tier").agg(
    Booking_Count=("Booking_ID", "count"),
    Avg_Slots_Booked=("Slots_Booked", lambda x: round(x.mean(), 2)),
    Avg_Net_BV=("Net_Booking_Value", lambda x: round(x.mean(), 2))
).reindex(tier_order).reset_index()

print(f"\n{'─'*70}")
print(f" OBJ 9 ▸ Voucher Discount Tier Elasticity")
print(f"{'─'*70}")
print(vt.to_string(index=False))
summary_frames["Voucher_Elasticity"] = vt

# ══════════════════════════════════════════════════════════════════════════
# OBJ 10 — Payment Mode Adoption & City Cross-Tabulation
# ══════════════════════════════════════════════════════════════════════════
pm = df_att.groupby("Payment_Mode").agg(
    Booking_Count=("Booking_ID", "count"),
    Net_BV=("Net_Booking_Value", "sum"),
    ABV=("Net_Booking_Value", "mean")
).reset_index()
pm["Revenue_Share_%"] = (pm["Net_BV"] / pm["Net_BV"].sum() * 100).round(2)
pm["Net_BV"] = pm["Net_BV"].round(2)
pm["ABV"] = pm["ABV"].round(2)
pm = pm.sort_values("Booking_Count", ascending=False)

cross = pd.crosstab(
    df_att["Center_City"],
    df_att["Payment_Mode"],
    normalize="index"
).mul(100).round(2)

print(f"\n{'─'*70}")
print(f" OBJ 10 ▸ Payment Mode Adoption")
print(f"{'─'*70}")
print(pm.to_string(index=False))
print(f"\n  Payment Mode Share (%) by City:")
print(cross.to_string())
summary_frames["Payment_Mode"] = pm

# ══════════════════════════════════════════════════════════════════════════
# Export Summary Report
# ══════════════════════════════════════════════════════════════════════════
with pd.ExcelWriter(OUT_PATH.replace(".csv", ".xlsx"), engine="openpyxl") if False else open(OUT_PATH, "w") as f:
    # Write all summaries as a single CSV with section headers
    for section, frame in summary_frames.items():
        f.write(f"\n## {section}\n")
        frame.to_csv(f, index=False)
        f.write("\n")

print(f"\n{'='*70}")
print(f"  ANALYSIS COMPLETE — Report saved to: {OUT_PATH}")
print(f"{'='*70}\n")
