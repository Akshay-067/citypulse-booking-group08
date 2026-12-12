# City Pulse Booking – Appointment Scheduling & Center Analytics

A reproducible **Medallion pipeline** (Bronze → Silver → Gold → BI) built with `pandas`, `numpy` and `matplotlib`.
It cleans a year (2025) of raw appointment-booking logs for wellness & lifestyle centers in **Mumbai, Pune, Bengaluru, Delhi and Hyderabad**, enriches them, computes leadership KPIs and renders 11 charts.

## Project Team (Group 08)

| S.No | Name | Roll No | Role | Contribution |
| :--- | :--- | :--- | :--- | :--- |
| 1 | Soham | AU25UG057 | Member | BI layer – `bi.py` (11 charts) |
| 2 | Akshay | AU25UG067 | Owner | Repository setup, Silver layer – `silver.py` |
| 3 | Abrar | AU25UG048 | Member | Silver layer – `silver.py`, README |
| 4 | Thanuja | AU25UG102 | Member | Bronze layer – `bronze.py` (10 cleaning rules) |
| 5 | Jyosha | AU25UG026 | Member |Gold layer – `gold.py` (10 analyses) |

## 1. Architecture

| Layer | Script | Purpose | Reads | Writes |
| :--- | :--- | :--- | :--- | :--- |
| Bronze | `scripts/bronze.py` | Data cleaning (10 objectives) | `data/raw_data.csv` | `data/bronze_data.csv` |
| Silver | `scripts/silver.py` | Data enrichment (7 objectives) | `data/bronze_data.csv` | `data/silver_data.csv` |
| Gold | `scripts/gold.py` | Center KPIs (10 analyses, `--city`) | `data/silver_data.csv` | `reports/gold_*.csv` |
| BI | `scripts/bi.py` | 11 charts | `data/silver_data.csv`, `reports/gold_*.csv` | `reports/*.png` |

```text
city-pulse-booking/
├── readme.md
├── setup.sh
├── requirement.txt
├── data/        raw_data.csv, bronze_data.csv, silver_data.csv
├── scripts/     bronze.py, silver.py, gold.py, bi.py
└── reports/     
```

> **Legacy files:** `scripts/clean.py`, `scripts/analysis.py`, `data/cleaned_booking_data.csv` and `data/booking_summary_report.csv` are from the first version of the project, before it was split into Bronze/Silver/Gold/BI layers. They are kept for reference only and are **not** part of the pipeline.

## 2. Setup & Run

```bash
bash setup.sh                       # creates .venv and installs requirement.txt
source .venv/bin/activate           # Windows: .venv\Scripts\activate

python scripts/bronze.py
python scripts/silver.py
python scripts/gold.py --city ALL
python scripts/bi.py
```

**Windows (PowerShell), without `setup.sh`:**

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirement.txt
New-Item -ItemType Directory -Force reports

python scripts/bronze.py
python scripts/silver.py
python scripts/gold.py --city ALL
python scripts/bi.py
```

Each script must run in this order: every layer reads the file written by the layer before it.

### CLI flags

| Script | Flag | Default | Description |
| :--- | :--- | :--- | :--- |
| `gold.py` | `--city` | `ALL` | `ALL`, `Mumbai`, `Pune`, `Bengaluru`, `Delhi` or `Hyderabad` (case-insensitive; `Bangalore`, `New Delhi`, `hyd` also accepted). Invalid values exit with a clear error. |

Gold CSV names are the same for every scope and every chart title shows the scope, so **re-run `gold.py` (with the city you want) before `bi.py`** and the charts will follow that scope.
Example: `python scripts/gold.py --city Pune && python scripts/bi.py`. In a city-scoped run, revenue share on the leaderboard is still measured against total *chain* revenue.

## 3. Bronze – Cleaning Rules

Raw: **1,235 rows → 1,111 clean rows**, 0 nulls (asserted).

| # | Rule | Effect |
| :--- | :--- | :--- |
| 1 | Drop exact duplicate rows; for repeated `Booking_ID`, keep the first *valid* record (parseable date and 1–20 slots) | −30 exact, −5 ID conflicts |
| 2 | Strip whitespace; Title Case for `Service_Category`, `Membership_Tier`, `Booking_Status`; map payment abbreviations (`CC`, `DC`, `Wallet`, `Venue`, `upi`…), nulls → `Unknown` | – |
| 3 | Map 19 city spellings/typos (`Mumabi`, `Bangalore`, `New Delhi`, `hyd`…) to 5 canonical cities | – |
| 4 | Parse 4 mixed date formats, drop invalid dates (`INVALID_DATE`, `2025-13-45`, `2025-02-30`) and nulls | −45 |
| 5 | `two`/`three` → 2/3; strip `$`, `,` from `Slot_Fee`; strip `days` from `Lead_Time_Days`; coerce to numeric | – |
| 6 | Voucher: `15%` → 0.15, `10` → 0.10, nulls → 0, values outside 0–0.50 reset to 0 | 56 reset |
| 7 | Zone imputed from city; `Member_ID` null → `WALK-IN`; tier null → `Standard`; `Slot_Fee <= 0` → median fee per `Package_Code` | – |
| 8 | Drop `Slots_Booked <= 0` or `> 20` (incl. system errors 500/999); negative lead time → median | −44 |
| 9 | Ratings outside 1–5 → NaN, imputed with the median rating per `Service_Category` (1 dp) | – |
| 10 | Assert zero nulls, print the row-audit log, export | – |

**Design note on dates.** The brief suggests `pd.to_datetime(..., format='mixed', dayfirst=True)`. With `dayfirst=True`, year-first strings like `2025/02/06` are read as 2025-**06**-02 (day and month swapped). `bronze.py` therefore parses year-first strings (`YYYY-MM-DD`, `YYYY/MM/DD`) with `dayfirst=False` and the rest (`DD/MM/YYYY`, `Mon DD, YYYY`) with `dayfirst=True`, using the same `format='mixed'` / `errors='coerce'` approach.

## 4. Silver – Enrichment Features (25 columns total)

| Feature | Definition |
| :--- | :--- |
| `Gross_Revenue` / `Net_Revenue` / `Voucher_Amount` | `Slots × Fee`; `Gross × (1 − Discount)`; `Gross − Net` |
| `Appointment_Month`, `Appointment_DayOfWeek`, `Is_Weekend` | `YYYY-MM`, day name, Sat/Sun flag |
| `Voucher_Tier` | `0% (Full Price)`, `1%–10% (Low)`, `11%–20% (Medium)`, `>20% (Deep)` |
| `Lead_Time_Bucket` | `Same-Day`, `Short (1–3 days)`, `Standard (4–7 days)`, `Advance (>7 days)` |
| `Is_Walk_In` | `Member_ID == 'WALK-IN'` |
| `Revenue_Lost` | `Gross_Revenue` for `Cancelled` / `No-Show`, else 0 |

Monetary columns are rounded to 2 dp and the layer asserts zero nulls.

## 5. Gold – Outputs (`reports/gold_*.csv`)

`topline_kpis`, `city_leaderboard`, `service_performance`, `top5_packages`, `monthly_trend`, `day_of_week`, `lead_time`, `membership_tier`, `status_overall`, `status_by_service`, `revenue_loss`, `leadtime_rating`, `voucher_elasticity`, `payment_mode`, `payment_by_city`.
KPIs use **Attended** bookings, except attendance rate and the status / revenue-loss audit, which use all bookings.

## 6. Key Findings (scope: ALL, 2025)

* **Topline:** 850 attended bookings, 1,940 slots, **$286.8K gross → $263.5K net** after $23.3K of vouchers; ABV **$310.00**.
* **Cities:** Bengaluru (25.8%) and Mumbai (25.1%) generate half of revenue. Pune and Delhi follow at about 19% each; Hyderabad trails at 10.9% with the lowest ABV ($286.78). Pune has the highest ABV ($330.91).
* **Services:** Home Consultation leads with $87.3K (33% of revenue); Tech Repair and Fitness Studio are the weakest at about $27K each. `PKG-HC-502` is the top package ($47.2K from just 57 bookings).
* **Seasonality:** September peaks (+30% MoM, $27.0K); February is the low (−34% MoM, $15.5K) and November dips again (−22%). Bookings are spread evenly across weekdays, so weekday mix is not a lever.
* **Lead time:** 56% of attended revenue comes from short (1–3 day) lead times. Lead time vs rating has **Pearson r = −0.63**, and mean rating falls from 4.62 (same-day) to 3.46 (>7 days), so long-advance bookings are the least satisfied.
* **Membership:** Silver and Gold generate 63% of revenue. Platinum has the lowest attendance (74.3%) and ABV ($280) despite being the top tier. Walk-ins attend at 78.4%.
* **Leakage:** 23.5% of bookings do not turn into attended visits; cancellations and no-shows cost **$65.8K gross (17.5% of gross revenue)**, with no-shows ($46.8K) being 2.5× cancellations. Fitness Studio has the most no-shows (13.9%), Tech Repair the most reschedules (9.1%).
* **Vouchers:** Deeper discounts do not lift basket size. Full-price bookings average $347 net versus $201 for >20% vouchers, and slots per booking stay around 2.0–2.5 across tiers.
* **Payments:** UPI dominates (37.9% of revenue, $342.77 ABV), strongest in Pune (40.5% of bookings). Hyderabad is the only city where debit cards (23%) outrank credit cards (17%).

## 7. Charts

![KPI summary](reports/01_kpi_summary.png)
![City revenue](reports/02_city_revenue.png)
![Service revenue](reports/03_service_revenue.png)
![Top 5 packages](reports/04_top5_packages.png)
![Monthly trend](reports/05_monthly_trend.png)
![Day and lead time](reports/06_day_and_leadtime.png)
![Membership tier](reports/07_membership_tier.png)
![Booking status](reports/08_booking_status.png)
![Lead time vs rating](reports/09_leadtime_vs_rating.png)
![Voucher tier](reports/10_voucher_tier.png)
![Payment by city](reports/11_payment_by_city.png)
