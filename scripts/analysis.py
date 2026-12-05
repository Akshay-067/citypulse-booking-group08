"""Print booking analytics and export every displayed metric to a tidy CSV."""
import argparse
from pathlib import Path

import pandas as pd

DATA = Path(__file__).resolve().parents[1] / "data"
STATUSES = ["Attended", "No-Show", "Cancelled", "Rescheduled"]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
NET = "Net_Booking_Value"
GROSS = "Gross_Booking_Value"


def analyze(all_bookings, status):
    selected = all_bookings.loc[all_bookings["Booking_Status"].eq(status)].copy()
    report = []

    def show(section, table, scope=status):
        print(f"\n{section} [{scope}]")
        print(table.to_string(float_format=lambda n: f"{n:,.2f}"))
        for key, row in table.iterrows():
            group = " / ".join(map(str, key)) if isinstance(key, tuple) else str(key)
            for metric, value in row.items():
                report.append((section, scope, group, metric, value))

    total = selected[NET].sum()
    gross = selected[GROSS].sum()
    show("Executive KPIs", pd.DataFrame([{
        "Bookings": len(selected), "Slots": selected["Slots_Booked"].sum(),
        "Gross_USD": gross, "Voucher_discount_USD": gross - total,
        "Net_USD": total, "Average_booking_USD": selected[NET].mean()
    }], index=["Total"]))

    def revenue_table(keys):
        table = selected.groupby(keys).agg(Net_USD=(NET, "sum"), Bookings=("Booking_ID", "size"),
                                           Average_booking_USD=(NET, "mean"))
        table["Revenue_share_pct"] = table["Net_USD"] / total * 100
        return table.sort_values("Net_USD", ascending=False)

    show("City leaderboard", revenue_table(["Center_Zone", "Center_City"]))
    category = selected.groupby("Service_Category").agg(
        Net_USD=(NET, "sum"), Slots=("Slots_Booked", "sum"), Average_discount_pct=("Voucher_Discount", "mean"))
    category["Average_discount_pct"] *= 100
    show("Service categories", category.sort_values("Net_USD", ascending=False))
    show("Top five packages", revenue_table("Package_Code").head(5))

    months = pd.period_range("2025-01", "2025-12", freq="M").astype(str)
    monthly = selected.groupby("Booking_Month").agg(Net_USD=(NET, "sum"), Bookings=("Booking_ID", "size"))
    monthly = monthly.reindex(months, fill_value=0)
    monthly["MoM_growth_pct"] = monthly["Net_USD"].pct_change(fill_method=None).mul(100).where(
        monthly["Net_USD"].shift().gt(0))
    show("Monthly trend", monthly)

    demand = {"Bookings": ("Booking_ID", "size"), "Slots": ("Slots_Booked", "sum"), "Net_USD": (NET, "sum")}
    daily = selected.groupby("Booking_DayOfWeek").agg(**demand).reindex(DAYS, fill_value=0)
    show("Daily demand", daily)
    selected["Day_type"] = selected["Booking_DayOfWeek"].isin(DAYS[-2:]).map({True: "Weekend", False: "Weekday"})
    show("Weekend and weekday totals", selected.groupby("Day_type").agg(**demand))

    tiers = selected.groupby("Membership_Tier").agg(
        Net_USD=(NET, "sum"), Average_booking_USD=(NET, "mean"), Average_discount_pct=("Voucher_Discount", "mean"))
    tiers["Average_discount_pct"] *= 100
    members = selected.loc[selected["Member_ID"].ne("WALK-IN")]
    frequency = members.groupby(["Membership_Tier", "Member_ID"]).size()
    tiers["Repeat_member_pct"] = frequency.gt(1).groupby(level=0).mean() * 100
    show("Membership tiers", tiers.reindex(["Platinum", "Gold", "Silver", "Standard"]))

    counts = all_bookings["Booking_Status"].value_counts().reindex(STATUSES, fill_value=0)
    show("Overall booking status", counts.to_frame("Bookings").assign(Share_pct=counts / len(all_bookings) * 100), "All")
    shares = pd.crosstab(all_bookings["Service_Category"], all_bookings["Booking_Status"], normalize="index") * 100
    show("Status share by service (%)", shares.reindex(columns=STATUSES, fill_value=0), "All")
    lost = all_bookings[all_bookings["Booking_Status"].isin(["No-Show", "Cancelled"])]
    loss = lost.groupby("Booking_Status").agg(Gross_value_lost_USD=(GROSS, "sum"))
    loss.loc["Total"] = loss.sum()
    show("No-show and cancellation value", loss, "All")

    corr = all_bookings["Lead_Time_Days"].corr(all_bookings["Experience_Rating"])
    show("Lead time and rating", pd.DataFrame({"Pearson_r": [corr]}, index=["All bookings"]), "All")
    windows = pd.cut(all_bookings["Lead_Time_Days"], [-1, 0, 3, 7, 14],
                     labels=["Same-Day (0d)", "1-3 Days", "4-7 Days", "8-14 Days"])
    lead = all_bookings.assign(No_show=all_bookings["Booking_Status"].eq("No-Show")).groupby(windows, observed=False)
    lead_table = lead.agg(Bookings=("Booking_ID", "size"), Average_rating=("Experience_Rating", "mean"),
                          No_show_pct=("No_show", "mean"))
    lead_table["No_show_pct"] *= 100
    show("Lead-time windows", lead_table, "All")

    bands = pd.cut(selected["Voucher_Discount"], [-1, 0, .10, .20, .80],
                   labels=["0% (Full Price)", "1%-10% (Low)", "11%-20% (Medium)", ">20% (Deep)"])
    show("Voucher tiers", selected.groupby(bands, observed=False).agg(
        Average_slots=("Slots_Booked", "mean"), Average_net_USD=(NET, "mean")))
    show("Payment modes", revenue_table("Payment_Mode"))
    mix = pd.crosstab(selected["Center_City"], selected["Payment_Mode"], normalize="index") * 100
    show("Payment share by city (%)", mix)
    return pd.DataFrame(report, columns=["Analysis", "Status_scope", "Group", "Metric", "Value"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--status", choices=STATUSES, default="Attended", help="Status for commercial summaries")
    args = parser.parse_args()
    data = pd.read_csv(DATA / "cleaned_booking_data.csv")
    result = analyze(data, args.status)
    result.to_csv(DATA / "booking_summary_report.csv", index=False, float_format="%.8f")
