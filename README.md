# City Pulse Booking — Data Cleaning & Analytics Pipeline

## Project Overview

City Pulse Booking manages in-store styling appointments, wellness spa sessions,
tech repair benches, fitness studio classes, and home consultations across
**Mumbai, Pune, Bengaluru, Delhi, and Hyderabad**.

This pipeline ingests 1,235 raw appointment booking records from 2025,
cleans them through a structured data pipeline (Bronze → Silver → Gold),
and produces business analytics reports.

---

## Project Team

| S.No | Name       | Roll No        | Role  |
|------|------------|----------------|-------|
| 1    | Soham | AU25UG057      | Member |
| 2    | Akshay   | AU25UG067     | Owner |
| 3    | Abrar   | AU25UG048     | Member |
| 4    | Jyoshna    | AU25UG026  | Member |
| 5    | Thanuja   | AU25UG102      | Member |

## Project Structure

```
city-pulse-booking/
├── README.md               ← This file (Knowledge Base documentation)
├── setup.sh                ← One-time workspace setup script
├── requirement.txt         ← Python dependencies
├── data/
│   ├── raw_data.csv                  ← Input: 1,235 raw booking records
│   ├── cleaned_booking_data.csv      ← Output of clean.py (Silver layer)
│   └── booking_summary_report.csv   ← Output of analysis.py (Gold layer)
└── scripts/
    ├── clean.py            ← 10 data cleaning objectives
    └── analysis.py         ← 10 business analytics objectives
```

---

## Setup & Execution

### Step 1: Run Setup (first time only)
```bash
bash setup.sh
```
This creates a virtual environment `.venv` and installs all dependencies.

### Step 2: Activate Virtual Environment
```bash
# macOS/Linux
source .venv/bin/activate

# Windows
.venv\Scripts\activate
```

### Step 3: Run the Pipeline
```bash
python scripts/clean.py
python scripts/analysis.py --status Attended
```

The `--status` flag is optional and defaults to `Attended`.
You can also run with other statuses: `No-Show`, `Cancelled`, `Rescheduled`.

---

## Data Hygiene Rules (`clean.py`)

| # | Objective | Rule Applied |
|---|-----------|--------------|
| 1 | Deduplication | Remove exact duplicate rows; keep first on duplicate Booking_ID |
| 2 | Text Standardization | Strip whitespace; Title Case for Membership_Tier & Service_Category; normalize Payment_Mode abbreviations |
| 3 | City Normalization | Map typos/variants → 5 canonical cities (Mumbai, Pune, Bengaluru, Delhi, Hyderabad) |
| 4 | Date Parsing | Parse 4 mixed date formats; drop rows with unparseable dates |
| 5 | Numeric Sanitization | Convert word numbers (two→2); strip $ and commas from Slot_Fee; strip 'days' suffix from Lead_Time_Days |
| 6 | Voucher Discount | Normalize to decimal (0.0–0.80); parse %; rescale whole numbers; set invalid to 0.0 |
| 7 | Domain Imputation | Impute Center_Zone from city; fill WALK-IN for missing Member_ID; impute Slot_Fee by Package_Code median |
| 8 | Slots Outlier | Drop rows where Slots_Booked ≤ 0 or > 100; impute negative Lead_Time_Days with median |
| 9 | Rating Validation | Invalidate Experience_Rating outside 1.0–5.0; impute with Service_Category median |
| 10 | Feature Engineering | Add Gross_Booking_Value, Net_Booking_Value, Booking_Month, Booking_DayOfWeek |

### Cleaning Results
- Raw records loaded: **1,235**
- Final clean records: **1,111**
- Records dropped: **124** (duplicates, invalid dates, invalid slot counts)
- New derived columns: 4

---

## Business Analytics (`analysis.py`)

| # | Analysis | Key Insight |
|---|----------|-------------|
| 1 | Executive KPIs | 850 attended bookings; Net Booking Value $263,502 |
| 2 | City Leaderboard | Bengaluru leads with 25.82% revenue share |
| 3 | Service Category | Home Consultation is top earner ($87,303) |
| 4 | Monthly Trend | Sep 2025 peak month (+43.94% MoM growth) |
| 5 | Day-of-Week | Friday highest bookings; Weekdays = 73.5% of revenue |
| 6 | Membership Tiers | Silver tier highest revenue; Gold highest ABV ($342) |
| 7 | Leakage Audit | $65,801 lost to No-Shows + Cancellations (17.6%) |
| 8 | Lead Time | Negative correlation (-0.62) — longer lead = lower rating |
| 9 | Voucher Elasticity | Full-price bookings have highest ABV ($347) |
| 10 | Payment Mode | UPI dominates with 37.85% revenue share across all cities |

---

## CLI Options

```bash
# Analyze only Attended bookings (default)
python scripts/analysis.py --status Attended

# Analyze No-Show bookings
python scripts/analysis.py --status No-Show

# Analyze Cancelled bookings
python scripts/analysis.py --status Cancelled
```

---

## Dependencies

```
pandas>=2.0.0
numpy>=1.24.0
matplotlib>=3.7.0
```

---

## Data Pipeline Architecture

```
raw_data.csv  →  [clean.py]  →  cleaned_booking_data.csv  →  [analysis.py]  →  booking_summary_report.csv
   (Bronze)                          (Silver)                                        (Gold)
```

This follows the **Medallion Architecture**:
- **Bronze**: Raw data as-is from source systems
- **Silver**: Cleaned, standardized, imputed data
- **Gold**: Enriched data ready for business intelligence and analysis
