from pathlib import Path

import pandas as pd

column_names = [
    "date",
    "Q-E",
    "ZN-E",
    "PH-E",
    "DBO-E",
    "DQO-E",
    "SS-E",
    "SSV-E",
    "SED-E",
    "COND-E",
    "PH-P",
    "DBO-P",
    "SS-P",
    "SSV-P",
    "SED-P",
    "COND-P",
    "PH-D",
    "DBO-D",
    "DQO-D",
    "SS-D",
    "SSV-D",
    "SED-D",
    "COND-D",
    "PH-S",
    "DBO-S",
    "DQO-S",
    "SS-S",
    "SSV-S",
    "SED-S",
    "COND-S",
    "RD-DBO-P",
    "RD-SS-P",
    "RD-SED-P",
    "RD-DBO-S",
    "RD-DQO-S",
    "RD-DBO-G",
    "RD-DQO-G",
    "RD-SS-G",
    "RD-SED-G",
]

repo_root = Path(__file__).resolve().parents[1]
data_path = repo_root / "water-treatment-plant" / "water-treatment.data.csv"

df = pd.read_csv(data_path, header=None, na_values="?")
df.columns = column_names

date_text = df["date"].astype(str).str.strip().str.replace(r"^D-", "", regex=True)
df["date"] = pd.to_datetime(date_text, format="%d/%m/%y")

for column in df.columns.drop("date"):
    df[column] = pd.to_numeric(df[column], errors="coerce").astype(float)

df.to_csv(repo_root / "uci_clean.csv", index=False)
