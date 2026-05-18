# Milestone 1 — UCI Data Calibration
# Run these 3 scripts in order.

# ── Setup ──
# pip install pandas ucimlrepo matplotlib seaborn numpy

# ── Directory structure you need ──
# milestone1/
# ├── step1_explore.py
# ├── step2_clean_and_stats.py
# ├── step3_validate.py
# └── data/           <-- create this folder
#     └── (outputs go here)

# ── Execution order ──
# mkdir -p data
# python step1_explore.py        # ~10 sec, downloads dataset
# python step2_clean_and_stats.py # ~5 sec, produces baselines.json
# python step3_validate.py        # ~10 sec, produces 4 validation plots

# ── What you should have when done ──
# data/
# ├── uci_raw.csv              (raw download)
# ├── uci_clean.csv            (cleaned, outliers removed)
# ├── baselines.json           (YOUR MAIN OUTPUT — feeds into simulator)
# ├── plot1_distributions.png
# ├── plot2_correlations.png
# ├── plot3_timeseries.png
# └── plot4_cod_vs_bod.png

# ── Pass/fail criteria ──
# All 5 validation checks in step3 must pass:
#   ✅ pH mean between 6.5-9.0
#   ✅ COD mean between 200-500
#   ✅ BOD < COD
#   ✅ COD-BOD correlation positive
#   ✅ pH CV < 0.15
