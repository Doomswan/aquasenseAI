"""
MILESTONE 1 — STEP 2: Clean data and extract statistical distributions.

This script takes the raw UCI data, handles missing values, and computes
the baseline statistics your simulator needs.

IMPORTANT CONTEXT:
The UCI dataset measures TREATED wastewater output (post-treatment).
Section 82 regulates UNTREATED industrial discharge (pre-treatment).
Treated values are much lower than untreated values because the plant
has already removed most pollutants.

We use the UCI data for two things:
1. Learn the SHAPE of the distributions (variability, correlations)
2. Scale the values UP to realistic untreated discharge levels

Typical untreated industrial discharge ranges:
  pH:   6.5 - 9.5
  COD:  200 - 600 mg/L
  BOD:  100 - 400 mg/L
  TSS:  150 - 500 mg/L

Typical treated output ranges (what UCI gives us):
  pH:   7.0 - 8.5
  COD:  20 - 120 mg/L
  BOD:  5 - 40 mg/L
  TSS:  5 - 30 mg/L

Usage:
    python step2_clean_and_stats.py
"""

import pandas as pd
import numpy as np
import json
import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = REPO_ROOT / "data"
CLEAN_INPUT_PATH = REPO_ROOT / "uci_clean.csv"

# ──────────────────────────────────────────────
# 2A. LOAD THE RAW DATA
# ──────────────────────────────────────────────
if not CLEAN_INPUT_PATH.exists():
    raise FileNotFoundError(
        f"Missing {CLEAN_INPUT_PATH}. Run scripts/preprocess.py before scripts/stats.py."
    )

df = pd.read_csv(CLEAN_INPUT_PATH)
print(f"Loaded {len(df)} rows")

# Our target columns (output stage)
COLUMN_MAP = {
    "PH-S":  "ph",
    "DBO-S": "bod",
    "DQO-S": "cod",
    "SS-S":  "tss",
}

# Also grab input columns to compute realistic input/output ratios
INPUT_MAP = {
    "PH-E":  "ph_input",
    "DBO-E": "bod_input",
    "DQO-E": "cod_input",
    "SS-E":  "tss_input",
}

# ──────────────────────────────────────────────
# 2B. HANDLE MISSING VALUES
# ──────────────────────────────────────────────
# Strategy: drop rows where ANY of our target columns are missing.
# We need complete rows for correlation analysis.

all_cols = list(COLUMN_MAP.keys()) + list(INPUT_MAP.keys())
available_cols = [c for c in all_cols if c in df.columns]

print(f"\n── Missing values before cleaning ──")
for col in available_cols:
    missing = df[col].isna().sum()
    print(f"  {col}: {missing}")

# Drop rows with missing values in our target columns
target_cols = [c for c in COLUMN_MAP.keys() if c in df.columns]
df_clean = df.dropna(subset=target_cols).copy()
print(f"\n✅ After dropping missing: {len(df_clean)} rows (dropped {len(df) - len(df_clean)})")

# ──────────────────────────────────────────────
# 2C. REMOVE OBVIOUS OUTLIERS
# ──────────────────────────────────────────────
# Use IQR method to flag extreme outliers that would skew statistics.
# These are likely sensor errors in the original data.

def remove_outliers_iqr(series, factor=3.0):
    """Returns a boolean mask of non-outlier rows (lenient factor)."""
    q1 = series.quantile(0.25)
    q3 = series.quantile(0.75)
    iqr = q3 - q1
    lower = q1 - factor * iqr
    upper = q3 + factor * iqr
    return (series >= lower) & (series <= upper)

mask = pd.Series(True, index=df_clean.index)
for col in target_cols:
    col_mask = remove_outliers_iqr(df_clean[col])
    removed = (~col_mask).sum()
    if removed > 0:
        print(f"  Flagged {removed} outliers in {col}")
    mask &= col_mask

df_clean = df_clean[mask].copy()
print(f"✅ After outlier removal: {len(df_clean)} rows")

# ──────────────────────────────────────────────
# 2D. COMPUTE OUTPUT-STAGE STATISTICS
# ──────────────────────────────────────────────
print("\n── Treated output statistics (what the UCI data gives us) ──")
output_stats = {}
for uci_col, our_name in COLUMN_MAP.items():
    if uci_col not in df_clean.columns:
        continue
    series = df_clean[uci_col]
    stats = {
        "uci_column": uci_col,
        "count": int(series.count()),
        "mean": round(float(series.mean()), 3),
        "std": round(float(series.std()), 3),
        "min": round(float(series.min()), 3),
        "max": round(float(series.max()), 3),
        "q25": round(float(series.quantile(0.25)), 3),
        "median": round(float(series.median()), 3),
        "q75": round(float(series.quantile(0.75)), 3),
    }
    output_stats[our_name] = stats
    print(f"\n  {our_name} ({uci_col}):")
    for k, v in stats.items():
        if k != "uci_column":
            print(f"    {k}: {v}")

# ──────────────────────────────────────────────
# 2E. COMPUTE INPUT-STAGE STATISTICS (for scaling reference)
# ──────────────────────────────────────────────
print("\n── Untreated input statistics (for scaling reference) ──")
input_stats = {}
for uci_col, our_name in INPUT_MAP.items():
    if uci_col not in df_clean.columns:
        continue
    series = df_clean[uci_col].dropna()
    if len(series) == 0:
        continue
    stats = {
        "mean": round(float(series.mean()), 3),
        "std": round(float(series.std()), 3),
        "min": round(float(series.min()), 3),
        "max": round(float(series.max()), 3),
    }
    input_stats[our_name] = stats
    print(f"  {our_name} ({uci_col}): mean={stats['mean']}, std={stats['std']}")

# ──────────────────────────────────────────────
# 2F. COMPUTE CORRELATION MATRIX
# ──────────────────────────────────────────────
# This tells us how parameters move together.
# Critical for making the simulator realistic.

df_renamed = df_clean[target_cols].rename(columns=COLUMN_MAP)

corr_matrix = df_renamed.corr()
print("\n── Correlation matrix (output stage) ──")
print(corr_matrix.round(3).to_string())

# Store as nested dict for JSON
corr_dict = {}
for param1 in corr_matrix.index:
    corr_dict[param1] = {}
    for param2 in corr_matrix.columns:
        corr_dict[param1][param2] = round(float(corr_matrix.loc[param1, param2]), 4)

# ──────────────────────────────────────────────
# 2G. COMPUTE COEFFICIENT OF VARIATION
# ──────────────────────────────────────────────
# CV = std/mean — tells us how "noisy" each parameter is relative
# to its scale. We preserve this ratio when scaling up to
# untreated levels.

print("\n── Coefficient of variation (noise ratio) ──")
cv_dict = {}
for param, stats in output_stats.items():
    cv = stats["std"] / stats["mean"] if stats["mean"] != 0 else 0
    cv_dict[param] = round(cv, 4)
    print(f"  {param}: CV = {cv:.4f} ({cv*100:.1f}% of mean)")

# ──────────────────────────────────────────────
# 2H. BUILD THE SIMULATOR BASELINES
# ──────────────────────────────────────────────
# Now we scale from treated output to untreated discharge.
# We keep the CV (noise ratio) and correlations from the real data,
# but shift the means and ranges to match typical industrial discharge.

INDUSTRIAL_DISCHARGE_TARGETS = {
    "ph":  {"mean": 7.8, "range_min": 5.5, "range_max": 10.5},
    "cod": {"mean": 320, "range_min": 50,  "range_max": 800},
    "bod": {"mean": 180, "range_min": 20,  "range_max": 600},
    "tss": {"mean": 250, "range_min": 30,  "range_max": 700},
}

# For temperature and toxicity (not in UCI), use domain knowledge
ADDITIONAL_PARAMS = {
    "temperature": {"mean": 20, "std": 3, "min": 8, "max": 50, "cv": 0.15},
    "toxicity":    {"mean": 0.15, "std": 0.08, "min": 0, "max": 1.0, "cv": 0.53},
}

simulator_baselines = {}
for param, target in INDUSTRIAL_DISCHARGE_TARGETS.items():
    cv = cv_dict.get(param, 0.2)  # fallback CV if missing
    std = target["mean"] * cv
    simulator_baselines[param] = {
        "mean": target["mean"],
        "std": round(std, 3),
        "min": target["range_min"],
        "max": target["range_max"],
        "cv_from_uci": cv,
        "uci_output_mean": output_stats.get(param, {}).get("mean"),
        "uci_output_std": output_stats.get(param, {}).get("std"),
    }

for param, values in ADDITIONAL_PARAMS.items():
    simulator_baselines[param] = {
        "mean": values["mean"],
        "std": values["std"],
        "min": values["min"],
        "max": values["max"],
        "cv_from_uci": values["cv"],
        "uci_output_mean": None,
        "uci_output_std": None,
    }

print("\n── Simulator baselines (scaled for untreated discharge) ──")
for param, bl in simulator_baselines.items():
    print(f"  {param}: mean={bl['mean']}, std={bl['std']}, range=[{bl['min']}, {bl['max']}]")

# ──────────────────────────────────────────────
# 2I. SAVE EVERYTHING
# ──────────────────────────────────────────────
calibration_output = {
    "metadata": {
        "source": "UCI Water Treatment Plant Dataset (id=106)",
        "url": "https://archive.ics.uci.edu/dataset/106/water+treatment+plant",
        "license": "CC BY 4.0",
        "rows_used": len(df_clean),
        "rows_total": len(df),
        "stage": "output (-S suffix columns)",
    },
    "uci_output_stats": output_stats,
    "uci_input_stats": input_stats,
    "correlations": corr_dict,
    "coefficients_of_variation": cv_dict,
    "simulator_baselines": simulator_baselines,
    "consent_limits": {
        "ph":          {"min": 6.0, "max": 10.0, "unit": ""},
        "cod":         {"min": None, "max": 500, "unit": "mg/L"},
        "bod":         {"min": None, "max": 350, "unit": "mg/L"},
        "tss":         {"min": None, "max": 400, "unit": "mg/L"},
        "temperature": {"min": None, "max": 43, "unit": "°C"},
        "toxicity":    {"min": None, "max": 0.5, "unit": "normalised"},
    },
}

os.makedirs(DATA_DIR, exist_ok=True)
with open(DATA_DIR / "baselines.json", "w") as f:
    json.dump(calibration_output, f, indent=2)

df_clean.to_csv(DATA_DIR / "uci_clean.csv", index=False)

print(f"\n✅ Saved {DATA_DIR / 'baselines.json'}")
print(f"✅ Saved {DATA_DIR / 'uci_clean.csv'} ({len(df_clean)} clean rows)")

print("""
╔══════════════════════════════════════════════════════════════╗
║  STEP 2 COMPLETE — What to verify:                          ║
║                                                              ║
║  1. Open data/baselines.json and check:                      ║
║     - simulator_baselines.cod.mean is ~320 (not 20-80)       ║
║     - simulator_baselines.ph.mean is ~7.8 (not 0 or 14)     ║
║     - correlations.cod.bod is POSITIVE (> 0.3)               ║
║     - correlations.ph.cod is NEGATIVE (COD up = pH down)     ║
║                                                              ║
║  2. If cod-bod correlation is < 0.2 or negative:             ║
║     The column mapping is probably wrong. Go back to         ║
║     step 1 and check which columns are DBO-S vs DQO-S.      ║
║                                                              ║
║  3. The CV values tell you how noisy each parameter is:      ║
║     - pH should have LOW CV (~0.02-0.05) — it's stable      ║
║     - COD/BOD should have HIGHER CV (~0.3-0.6) — variable   ║
║     If pH has CV > 0.3, something is wrong.                  ║
╚══════════════════════════════════════════════════════════════╝
""")
