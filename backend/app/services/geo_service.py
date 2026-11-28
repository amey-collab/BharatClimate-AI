from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Tuple

import pandas as pd


@dataclass(frozen=True)
class Coordinate:
    latitude: float
    longitude: float


def _find_coordinate_columns(df: pd.DataFrame) -> Tuple[str, str]:
    # Common variants
    candidates_lat = [
        "Latitude",
        "latitude",
        "Lat",
        "lat",
        "LAT",
    ]
    candidates_lon = [
        "Longitude",
        "longitude",
        "Lon",
        "lon",
        "LON",
    ]

    lat_col = next((c for c in candidates_lat if c in df.columns), None)
    lon_col = next((c for c in candidates_lon if c in df.columns), None)

    if lat_col and lon_col:
        return lat_col, lon_col

    # Try fuzzy match
    for c in df.columns:
        cl = c.lower()
        if lat_col is None and (cl == "latitude" or cl.endswith("_latitude") or cl.endswith(" lat")):
            lat_col = c
        if lon_col is None and (cl == "longitude" or cl.endswith("_longitude") or cl.endswith(" lon")):
            lon_col = c

    if lat_col and lon_col:
        return lat_col, lon_col

    raise ValueError("Dataset does not contain latitude/longitude columns")


def build_city_coordinates_from_dataset(dataset_df: pd.DataFrame) -> Dict[Tuple[str, str], Coordinate]:
    """Build coordinates from dataset columns.

    If the dataset does not include coordinate columns, this will return an empty
    dict so callers can decide whether to fail.
    """

    required = {"City", "State"}
    if not required.issubset(dataset_df.columns):
        raise ValueError("Dataset must contain City and State columns")

    try:
        lat_col, lon_col = _find_coordinate_columns(dataset_df)
    except ValueError:
        return {}

    tmp = dataset_df[["City", "State", lat_col, lon_col]].copy()
    tmp[lat_col] = pd.to_numeric(tmp[lat_col], errors="coerce")
    tmp[lon_col] = pd.to_numeric(tmp[lon_col], errors="coerce")
    tmp = tmp.dropna(subset=[lat_col, lon_col])
    tmp = tmp[(tmp[lat_col].between(-90, 90)) & (tmp[lon_col].between(-180, 180))]

    coords: Dict[Tuple[str, str], Coordinate] = {}
    for (city, state), grp in tmp.groupby(["City", "State"]):
        lat_series = grp[lat_col]
        lon_series = grp[lon_col]

        lat = float(lat_series.mode().iloc[0]) if not lat_series.mode().empty else float(lat_series.iloc[0])
        lon = float(lon_series.mode().iloc[0]) if not lon_series.mode().empty else float(lon_series.iloc[0])
        coords[(city, state)] = Coordinate(latitude=lat, longitude=lon)

    return coords


