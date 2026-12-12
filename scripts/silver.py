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
