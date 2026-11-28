from __future__ import annotations

from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[3]
DATASET_PATH = ROOT / "india_weather_rainfall_data.xlsx"


def generate_dataset_summary_report(dataset_path: Path = DATASET_PATH) -> dict:
    df = pd.read_excel(dataset_path)
    df["date_of_record"] = pd.to_datetime(df["date_of_record"], errors="coerce")

    summary = {
        "Total Rows": int(df.shape[0]),
        "Total Columns": int(df.shape[1]),
        "Date Range": f"{df['date_of_record'].min()} to {df['date_of_record'].max()}",
        "Unique Stations": int(df["station_name"].nunique()),
        "Unique Districts": int(df["district"].nunique()),
        "Unique States": int(df["state"].nunique()),
        "Missing Values": int(df.isna().sum().sum()),
    }

    lat = df["latitude"].dropna().astype(float)
    lon = df["longitude"].dropna().astype(float)
    summary["Latitude Coverage"] = (float(lat.min()), float(lat.max())) if len(lat) else None
    summary["Longitude Coverage"] = (float(lon.min()), float(lon.max())) if len(lon) else None

    return summary


if __name__ == "__main__":
    report = generate_dataset_summary_report()
    print(report)

