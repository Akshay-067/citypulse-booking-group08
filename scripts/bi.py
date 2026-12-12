"""
BI layer - business intelligence charts.

Reads  : data/silver_data.csv, reports/gold_*.csv  (run gold.py first)
Writes : reports/01_kpi_summary.png ... reports/11_payment_by_city.png
"""
from pathlib import Path
import textwrap

import matplotlib
matplotlib.use("Agg")  # headless-safe backend
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
SILVER_PATH = ROOT / "data" / "silver_data.csv"
REPORTS = ROOT / "reports"

PALETTE = ["#2E5EAA", "#E07A5F", "#3D9970", "#F2B134", "#7B5EA7", "#8D99AE"]
PRIMARY, ACCENT, GOOD, BAD = PALETTE[0], PALETTE[1], PALETTE[2], "#C0392B"

plt.rcParams.update({
    "figure.dpi": 110, "savefig.dpi": 150, "font.size": 10,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.titlesize": 13, "axes.titleweight": "bold", "axes.labelsize": 10,
})
money = FuncFormatter(lambda x, _: f"${x:,.0f}")


def load(name):
    path = REPORTS / name
    if not path.exists():
        raise SystemExit(f"Missing {path.relative_to(ROOT)} - run `python scripts/gold.py` first.")
    return pd.read_csv(path)


def save(fig, name):
    fig.tight_layout()
    fig.savefig(REPORTS / name, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"  saved reports/{name}")


def wrap(labels, width=14):
    return ["\n".join(textwrap.wrap(str(l), width)) or str(l) for l in labels]


def bar_labels(ax, bars, fmt="${:,.0f}", fontsize=9, pad=3):
    for b in bars:
        ax.annotate(fmt.format(b.get_height()), (b.get_x() + b.get_width() / 2, b.get_height()),
                    ha="center", va="bottom", fontsize=fontsize, xytext=(0, pad),
                    textcoords="offset points")


def main():
    print("=" * 70)
    print("BI LAYER - CHART GENERATION")
    print("=" * 70)
    silver = pd.read_csv(SILVER_PATH)
    kpi = load("gold_topline_kpis.csv").set_index("Metric")["Value"]
    scope = kpi["Scope"]
    scope_txt = "All Cities" if scope == "ALL" else scope
    print(f"Silver rows: {len(silver):,} | gold scope: {scope_txt}\n")

    # 1. KPI summary card ---------------------------------------------------
    fig, ax = plt.subplots(figsize=(10, 4.6))
    ax.axis("off")
    ax.set_title(f"Executive KPI Summary – {scope_txt} (Attended Bookings, 2025)", pad=14)
    cards = [
        ("Attended Bookings", f"{float(kpi['Total Attended Bookings']):,.0f}"),
        ("Slots Booked", f"{float(kpi['Total Slots Booked']):,.0f}"),
        ("Gross Revenue", f"${float(kpi['Gross Revenue']):,.0f}"),
        ("Voucher Discount", f"${float(kpi['Total Voucher Discount']):,.0f}"),
        ("Net Revenue", f"${float(kpi['Net Revenue']):,.0f}"),
        ("Avg Booking Value", f"${float(kpi['Average Booking Value (ABV)']):,.2f}"),
    ]
    for i, (label, value) in enumerate(cards):
        col, row = i % 3, i // 3
        x, y = 0.02 + col * 0.33, 0.52 - row * 0.5
        ax.add_patch(plt.Rectangle((x, y), 0.29, 0.42, transform=ax.transAxes,
                                   facecolor=PALETTE[i % 3] if i != 4 else GOOD,
                                   alpha=0.12, edgecolor=PALETTE[i % 3] if i != 4 else GOOD, lw=1.5))
        ax.text(x + 0.145, y + 0.28, value, transform=ax.transAxes, ha="center",
                fontsize=22, fontweight="bold", color="#1b1b1b")
        ax.text(x + 0.145, y + 0.10, label, transform=ax.transAxes, ha="center",
                fontsize=11, color="#444")
    save(fig, "01_kpi_summary.png")

    # 2. City revenue -------------------------------------------------------
    city = load("gold_city_leaderboard.csv")
    fig, ax = plt.subplots(figsize=(8.5, 5))
    bars = ax.bar(city["Center_City"], city["Net_Revenue"], color=PRIMARY)
    for b, share in zip(bars, city["Revenue_Share_Pct"]):
        ax.annotate(f"${b.get_height():,.0f}\n({share:.1f}%)", (b.get_x() + b.get_width() / 2, b.get_height()),
                    ha="center", va="bottom", fontsize=9, xytext=(0, 3), textcoords="offset points")
    ax.set_ylim(0, city["Net_Revenue"].max() * 1.18)
    ax.yaxis.set_major_formatter(money)
    ax.set_title(f"Net Revenue by City (% share of chain) – {scope_txt}")
    ax.set_xlabel("Center City"); ax.set_ylabel("Net Revenue (USD)")
    save(fig, "02_city_revenue.png")

    # 3. Service revenue ----------------------------------------------------
    svc = load("gold_service_performance.csv").sort_values("Net_Revenue")
    fig, ax = plt.subplots(figsize=(8.5, 4.8))
    bars = ax.barh(svc["Service_Category"], svc["Net_Revenue"], color=PALETTE[2])
    for b in bars:
        ax.annotate(f"${b.get_width():,.0f}", (b.get_width(), b.get_y() + b.get_height() / 2),
                    va="center", fontsize=9, xytext=(4, 0), textcoords="offset points")
    ax.set_xlim(0, svc["Net_Revenue"].max() * 1.15)
    ax.xaxis.set_major_formatter(money)
    ax.set_title(f"Net Revenue by Service Category – {scope_txt}")
    ax.set_xlabel("Net Revenue (USD)"); ax.set_ylabel("Service Category")
    save(fig, "03_service_revenue.png")

    # 4. Top 5 packages -----------------------------------------------------
    top5 = load("gold_top5_packages.csv")
    fig, ax = plt.subplots(figsize=(8.5, 5))
    bars = ax.bar(top5["Package_Code"], top5["Net_Revenue"], color=ACCENT)
    bar_labels(ax, bars)
    ax.set_ylim(0, top5["Net_Revenue"].max() * 1.12)
    ax.set_xticks(range(len(top5)))
    ax.set_xticklabels([f"{p}\n{wrap([s], 16)[0]}" for p, s in zip(top5["Package_Code"], top5["Service_Category"])],
                       fontsize=9)
    ax.yaxis.set_major_formatter(money)
    ax.set_title(f"Top 5 Packages by Net Revenue – {scope_txt}")
    ax.set_xlabel("Package"); ax.set_ylabel("Net Revenue (USD)")
    save(fig, "04_top5_packages.png")

    # 5. Monthly trend ------------------------------------------------------
    m = load("gold_monthly_trend.csv")
    fig, ax = plt.subplots(figsize=(11, 5.2))
    ax.plot(m["Appointment_Month"], m["Net_Revenue"], marker="o", color=PRIMARY, lw=2.2)
    ax.fill_between(m["Appointment_Month"], m["Net_Revenue"], alpha=0.08, color=PRIMARY)
    for x, y, g in zip(m["Appointment_Month"], m["Net_Revenue"], m["MoM_Growth_Pct"]):
        if pd.isna(g):
            continue
        ax.annotate(f"{g:+.1f}%", (x, y), xytext=(0, 10 if g >= 0 else -16), textcoords="offset points",
                    ha="center", fontsize=8.5, fontweight="bold", color=GOOD if g >= 0 else BAD)
    ax.set_ylim(m["Net_Revenue"].min() * 0.8, m["Net_Revenue"].max() * 1.12)
    ax.yaxis.set_major_formatter(money)
    ax.tick_params(axis="x", rotation=45)
    ax.grid(axis="y", alpha=0.25)
    ax.set_title(f"Monthly Net Revenue with MoM Growth – {scope_txt}")
    ax.set_xlabel("Appointment Month"); ax.set_ylabel("Net Revenue (USD)")
    save(fig, "05_monthly_trend.png")

    # 6. Day of week & lead time -------------------------------------------
    dow, lead = load("gold_day_of_week.csv"), load("gold_lead_time.csv")
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(14, 5.2))
    bars = a1.bar(dow["Appointment_DayOfWeek"], dow["Net_Revenue"],
                  color=[ACCENT if d in ("Saturday", "Sunday") else PRIMARY for d in dow["Appointment_DayOfWeek"]])
    bar_labels(a1, bars, fontsize=8)
    a1.set_ylim(0, dow["Net_Revenue"].max() * 1.12)
    a1.set_title("Net Revenue by Weekday (weekend highlighted)")
    a1.set_xlabel("Day of Week"); a1.set_ylabel("Net Revenue (USD)")
    a1.yaxis.set_major_formatter(money); a1.tick_params(axis="x", rotation=30)
    bars = a2.bar(wrap(lead["Lead_Time_Bucket"], 12), lead["Net_Revenue"], color=PALETTE[2])
    bar_labels(a2, bars, fontsize=8)
    a2.set_ylim(0, lead["Net_Revenue"].max() * 1.12)
    a2.set_title("Net Revenue by Lead Time Bucket")
    a2.set_xlabel("Lead Time Bucket"); a2.set_ylabel("Net Revenue (USD)")
    a2.yaxis.set_major_formatter(money)
    fig.suptitle(f"Day-of-Week & Lead-Time Performance – {scope_txt}", fontsize=14, fontweight="bold")
    save(fig, "06_day_and_leadtime.png")

    # 7. Membership tier ----------------------------------------------------
    tier = load("gold_membership_tier.csv")
    fig, ax = plt.subplots(figsize=(9, 5.2))
    bars = ax.bar(tier["Membership_Tier"], tier["Net_Revenue"], color=PRIMARY, label="Net Revenue")
    bar_labels(ax, bars, fontsize=8.5)
    ax.set_ylim(0, tier["Net_Revenue"].max() * 1.9)  # leave headroom: line sits above bars
    ax.yaxis.set_major_formatter(money)
    ax.set_xlabel("Membership Tier"); ax.set_ylabel("Net Revenue (USD)")
    ax2 = ax.twinx()
    ax2.spines["right"].set_visible(True)
    ax2.plot(tier["Membership_Tier"], tier["Attendance_Rate_Pct"], color=ACCENT, marker="D", lw=2,
             label="Attendance Rate")
    for x, y in zip(tier["Membership_Tier"], tier["Attendance_Rate_Pct"]):
        ax2.annotate(f"{y:.1f}%", (x, y), xytext=(0, 8), textcoords="offset points", ha="center",
                     fontsize=8.5, color=ACCENT, fontweight="bold")
    r_min, r_max = tier["Attendance_Rate_Pct"].min(), tier["Attendance_Rate_Pct"].max()
    ax2.set_ylim(r_min - 40, r_max + 6)  # keeps the rate line above the revenue bars
    ax2.set_ylabel("Attendance Rate (%)")
    h1, l1 = ax.get_legend_handles_labels(); h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, loc="upper center", ncol=2, frameon=False, bbox_to_anchor=(0.5, -0.12))
    ax.set_title(f"Net Revenue & Attendance Rate by Membership Tier – {scope_txt}")
    save(fig, "07_membership_tier.png")

    # 8. Booking status -----------------------------------------------------
    st = load("gold_status_overall.csv")
    fig, ax = plt.subplots(figsize=(7.5, 6))
    wedges, _, autotexts = ax.pie(
        st["Bookings"], labels=st["Booking_Status"], autopct="%1.1f%%", startangle=90,
        colors=[GOOD, ACCENT, BAD, PALETTE[3]], pctdistance=0.78,
        wedgeprops=dict(width=0.45, edgecolor="white"))
    for t in autotexts:
        t.set_color("white"); t.set_fontweight("bold")
    ax.text(0, 0, f"{int(st['Bookings'].sum()):,}\nbookings", ha="center", va="center", fontsize=12, fontweight="bold")
    ax.set_title(f"Booking Status Distribution – {scope_txt}")
    save(fig, "08_booking_status.png")

    # 9. Lead time vs rating ------------------------------------------------
    lr = load("gold_leadtime_rating.csv")
    fig, ax = plt.subplots(figsize=(8.5, 5))
    bars = ax.bar(wrap(lr["Lead_Time_Bucket"], 12), lr["Mean_Experience_Rating"], color=PALETTE[4])
    bar_labels(ax, bars, fmt="{:.2f}")
    ax.set_ylim(0, 5.3)
    ax.axhline(5, color="#999", ls=":", lw=1)
    corr = lr["Pearson_Correlation_All"].iloc[0]
    ax.text(0.98, 0.04, f"Pearson r (lead days vs rating) = {corr:.2f}", transform=ax.transAxes,
            ha="right", fontsize=10, bbox=dict(boxstyle="round", fc="#f4f4f4", ec="#ccc"))
    ax.set_title(f"Mean Experience Rating by Lead Time Bucket – {scope_txt}")
    ax.set_xlabel("Lead Time Bucket"); ax.set_ylabel("Mean Experience Rating (1–5)")
    save(fig, "09_leadtime_vs_rating.png")

    # 10. Voucher tier ------------------------------------------------------
    vt = load("gold_voucher_elasticity.csv")
    fig, ax = plt.subplots(figsize=(8.5, 5))
    bars = ax.bar(wrap(vt["Voucher_Tier"], 14), vt["Avg_Net_Revenue_per_Booking"], color=PALETTE[3])
    bar_labels(ax, bars)
    ax.set_ylim(0, vt["Avg_Net_Revenue_per_Booking"].max() * 1.15)
    ax.yaxis.set_major_formatter(money)
    ax.set_title(f"Average Net Revenue per Booking by Voucher Tier – {scope_txt}")
    ax.set_xlabel("Voucher Discount Tier"); ax.set_ylabel("Avg Net Revenue per Booking (USD)")
    save(fig, "10_voucher_tier.png")

    # 11. Payment by city (stacked) ----------------------------------------
    pc = load("gold_payment_by_city.csv").set_index("Center_City")
    fig, ax = plt.subplots(figsize=(9.5, 5.5))
    bottom = np.zeros(len(pc))
    for color, mode in zip(PALETTE, pc.columns):
        vals = pc[mode].values
        bars = ax.bar(pc.index, vals, bottom=bottom, label=mode, color=color, edgecolor="white")
        for b, v, btm in zip(bars, vals, bottom):
            if v >= 5:
                ax.text(b.get_x() + b.get_width() / 2, btm + v / 2, f"{v:.0f}%", ha="center",
                        va="center", fontsize=8.5, color="white", fontweight="bold")
        bottom += vals
    ax.set_ylim(0, 100)
    ax.set_title(f"Payment Mode Share (%) by City – {scope_txt}")
    ax.set_xlabel("Center City"); ax.set_ylabel("Share of Attended Bookings (%)")
    ax.legend(title="Payment Mode", bbox_to_anchor=(1.02, 1), loc="upper left", frameon=False)
    save(fig, "11_payment_by_city.png")

    print("\nAll 11 charts generated in reports/")
    print("=" * 70)


if __name__ == "__main__":
    main()
