"""
MILESTONE 1 — STEP 3: Validate your calibration visually.

This produces 4 plots that prove your calibration worked:
1. Distribution of each output parameter (histograms)
2. Correlation heatmap
3. Time series of output parameters (shows daily patterns)
4. Scatter plot of COD vs BOD (should show positive correlation)

If these look wrong, go back to step 2 before building the simulator.

Usage:
    python step3_validate.py
"""

import pandas as pd
import numpy as np
import json
import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = REPO_ROOT / "data"
DATA_DIR.mkdir(exist_ok=True)
os.environ.setdefault("MPLCONFIGDIR", str(DATA_DIR / ".matplotlib"))

import matplotlib

matplotlib.use('Agg')  # Non-interactive backend
import matplotlib.pyplot as plt

# ──────────────────────────────────────────────
# LOAD DATA
# ──────────────────────────────────────────────
df = pd.read_csv(DATA_DIR / "uci_clean.csv")
with open(DATA_DIR / "baselines.json", "r") as f:
    calibration = json.load(f)

COLUMN_MAP = {"PH-S": "pH", "DBO-S": "BOD", "DQO-S": "COD", "SS-S": "TSS"}
target_cols = [c for c in COLUMN_MAP.keys() if c in df.columns]

print(f"Loaded {len(df)} clean rows")

# ──────────────────────────────────────────────
# PLOT 1: DISTRIBUTIONS
# ──────────────────────────────────────────────
fig, axes = plt.subplots(2, 2, figsize=(12, 8))
fig.suptitle("UCI Output Parameter Distributions (Treated Wastewater)", fontsize=14, fontweight="bold")

for idx, (uci_col, label) in enumerate(COLUMN_MAP.items()):
    if uci_col not in df.columns:
        continue
    ax = axes[idx // 2][idx % 2]
    data = df[uci_col].dropna()
    ax.hist(data, bins=30, color="#06B6D4", edgecolor="#0E7490", alpha=0.8)
    ax.axvline(data.mean(), color="#EF4444", linestyle="--", linewidth=2, label=f"Mean: {data.mean():.1f}")
    ax.axvline(data.median(), color="#F59E0B", linestyle="--", linewidth=2, label=f"Median: {data.median():.1f}")
    ax.set_title(f"{label} ({uci_col})", fontsize=12, fontweight="bold")
    ax.set_xlabel("Value")
    ax.set_ylabel("Frequency")
    ax.legend(fontsize=9)

plt.tight_layout()
plt.savefig(DATA_DIR / "plot1_distributions.png", dpi=150, bbox_inches="tight")
print(f"✅ Saved {DATA_DIR / 'plot1_distributions.png'}")

# ──────────────────────────────────────────────
# PLOT 2: CORRELATION HEATMAP
# ──────────────────────────────────────────────
df_renamed = df[target_cols].rename(columns=COLUMN_MAP)
corr = df_renamed.corr()

fig, ax = plt.subplots(figsize=(8, 6))
im = ax.imshow(corr.values, cmap="RdBu_r", vmin=-1, vmax=1, aspect="auto")

ax.set_xticks(range(len(corr.columns)))
ax.set_yticks(range(len(corr.columns)))
ax.set_xticklabels(corr.columns, fontsize=11)
ax.set_yticklabels(corr.columns, fontsize=11)

for i in range(len(corr)):
    for j in range(len(corr)):
        val = corr.values[i, j]
        color = "white" if abs(val) > 0.5 else "black"
        ax.text(j, i, f"{val:.3f}", ha="center", va="center", fontsize=12, color=color, fontweight="bold")

plt.colorbar(im, ax=ax, label="Pearson Correlation")
ax.set_title("Parameter Correlation Matrix (Output Stage)", fontsize=13, fontweight="bold")
plt.tight_layout()
plt.savefig(DATA_DIR / "plot2_correlations.png", dpi=150, bbox_inches="tight")
print(f"✅ Saved {DATA_DIR / 'plot2_correlations.png'}")

# ──────────────────────────────────────────────
# PLOT 3: TIME SERIES
# ──────────────────────────────────────────────
fig, axes = plt.subplots(4, 1, figsize=(14, 10), sharex=True)
fig.suptitle("Output Parameters Over 527 Days", fontsize=14, fontweight="bold")

colors = {"pH": "#06B6D4", "BOD": "#10B981", "COD": "#F59E0B", "TSS": "#EF4444"}

for idx, (uci_col, label) in enumerate(COLUMN_MAP.items()):
    if uci_col not in df.columns:
        continue
    ax = axes[idx]
    data = df[uci_col].values
    ax.plot(data, color=colors.get(label, "#666"), linewidth=0.8, alpha=0.9)
    ax.axhline(y=np.nanmean(data), color="#666", linestyle="--", linewidth=1, alpha=0.5)
    ax.set_ylabel(label, fontsize=11, fontweight="bold")
    ax.grid(True, alpha=0.2)

    # Highlight any spikes (> 2 std from mean)
    mean_val = np.nanmean(data)
    std_val = np.nanstd(data)
    spike_mask = np.abs(data - mean_val) > 2 * std_val
    spike_indices = np.where(spike_mask)[0]
    if len(spike_indices) > 0:
        ax.scatter(spike_indices, data[spike_indices], color="#EF4444", s=15, zorder=5, label=f"{len(spike_indices)} spikes")
        ax.legend(fontsize=9)

axes[-1].set_xlabel("Day", fontsize=11)
plt.tight_layout()
plt.savefig(DATA_DIR / "plot3_timeseries.png", dpi=150, bbox_inches="tight")
print(f"✅ Saved {DATA_DIR / 'plot3_timeseries.png'}")

# ──────────────────────────────────────────────
# PLOT 4: COD vs BOD SCATTER
# ──────────────────────────────────────────────
fig, ax = plt.subplots(figsize=(8, 6))

if "DQO-S" in df.columns and "DBO-S" in df.columns:
    cod = df["DQO-S"].dropna()
    bod = df["DBO-S"].dropna()
    # Align indices
    common = cod.index.intersection(bod.index)
    cod = cod.loc[common]
    bod = bod.loc[common]

    ax.scatter(cod, bod, alpha=0.5, s=20, color="#06B6D4", edgecolors="#0E7490", linewidth=0.5)

    # Add trend line
    z = np.polyfit(cod, bod, 1)
    p = np.poly1d(z)
    x_line = np.linspace(cod.min(), cod.max(), 100)
    ax.plot(x_line, p(x_line), color="#EF4444", linewidth=2, linestyle="--",
            label=f"Trend: BOD = {z[0]:.3f}×COD + {z[1]:.1f}")

    corr_val = cod.corr(bod)
    ax.set_title(f"COD vs BOD (r = {corr_val:.3f})", fontsize=13, fontweight="bold")
    ax.set_xlabel("COD — DQO-S (mg/L)", fontsize=11)
    ax.set_ylabel("BOD — DBO-S (mg/L)", fontsize=11)
    ax.legend(fontsize=10)
    ax.grid(True, alpha=0.2)

    # Validation check
    if corr_val > 0.3:
        print(f"  ✅ COD-BOD correlation = {corr_val:.3f} (positive — correct)")
    elif corr_val > 0:
        print(f"  ⚠️ COD-BOD correlation = {corr_val:.3f} (weak positive — check data)")
    else:
        print(f"  ❌ COD-BOD correlation = {corr_val:.3f} (NEGATIVE — column mapping is wrong!)")

plt.tight_layout()
plt.savefig(DATA_DIR / "plot4_cod_vs_bod.png", dpi=150, bbox_inches="tight")
print(f"✅ Saved {DATA_DIR / 'plot4_cod_vs_bod.png'}")

# ──────────────────────────────────────────────
# SUMMARY VALIDATION
# ──────────────────────────────────────────────
print("\n" + "=" * 60)
print("CALIBRATION VALIDATION SUMMARY")
print("=" * 60)

baselines = calibration["simulator_baselines"]
checks_passed = 0
checks_total = 0

# Check 1: pH mean is reasonable
checks_total += 1
ph_mean = baselines.get("ph", {}).get("mean", 0)
if 6.5 <= ph_mean <= 9.0:
    print(f"  ✅ pH mean = {ph_mean} (reasonable)")
    checks_passed += 1
else:
    print(f"  ❌ pH mean = {ph_mean} (should be 6.5-9.0)")

# Check 2: COD mean is in industrial range
checks_total += 1
cod_mean = baselines.get("cod", {}).get("mean", 0)
if 200 <= cod_mean <= 500:
    print(f"  ✅ COD mean = {cod_mean} (industrial range)")
    checks_passed += 1
else:
    print(f"  ❌ COD mean = {cod_mean} (should be 200-500)")

# Check 3: BOD < COD (always true in real wastewater)
checks_total += 1
bod_mean = baselines.get("bod", {}).get("mean", 0)
if bod_mean < cod_mean:
    print(f"  ✅ BOD ({bod_mean}) < COD ({cod_mean}) — correct relationship")
    checks_passed += 1
else:
    print(f"  ❌ BOD ({bod_mean}) >= COD ({cod_mean}) — should be BOD < COD")

# Check 4: Correlations exist
checks_total += 1
corr_data = calibration.get("correlations", {})
cod_bod_corr = corr_data.get("cod", {}).get("bod", 0)
if cod_bod_corr > 0:
    print(f"  ✅ COD-BOD correlation = {cod_bod_corr} (positive)")
    checks_passed += 1
else:
    print(f"  ❌ COD-BOD correlation = {cod_bod_corr} (should be positive)")

# Check 5: CV values are sensible
checks_total += 1
cv_data = calibration.get("coefficients_of_variation", {})
ph_cv = cv_data.get("ph", 1)
if ph_cv < 0.15:
    print(f"  ✅ pH CV = {ph_cv} (low variability — correct)")
    checks_passed += 1
else:
    print(f"  ❌ pH CV = {ph_cv} (too high — pH should be stable)")

print(f"\n  RESULT: {checks_passed}/{checks_total} checks passed")

if checks_passed == checks_total:
    print("""
╔══════════════════════════════════════════════════════════════╗
║  ✅ MILESTONE 1 COMPLETE                                     ║
║                                                              ║
║  Your calibration data is valid. You now have:               ║
║                                                              ║
║  data/baselines.json     — simulator config with:            ║
║    • Mean, std, min, max for each parameter                  ║
║    • Correlation matrix                                      ║
║    • Coefficient of variation                                ║
║    • Section 82 consent limits                               ║
║                                                              ║
║  data/uci_clean.csv      — cleaned UCI data (for M5)         ║
║  data/plot[1-4]_*.png    — validation plots                  ║
║                                                              ║
║  NEXT: Move to Milestone 2 — build the sensor simulator      ║
║  using data/baselines.json as the config source.             ║
╚══════════════════════════════════════════════════════════════╝
""")
else:
    print("""
╔══════════════════════════════════════════════════════════════╗
║  ⚠️  SOME CHECKS FAILED — Review the errors above.          ║
║                                                              ║
║  Common fixes:                                               ║
║  - Column mapping wrong → check DBO-S vs DQO-S in step 1    ║
║  - pH out of range → check PH-S column isn't conductivity    ║
║  - Negative correlation → columns might be swapped           ║
║                                                              ║
║  Don't proceed to M2 until all checks pass.                  ║
╚══════════════════════════════════════════════════════════════╝
""")
