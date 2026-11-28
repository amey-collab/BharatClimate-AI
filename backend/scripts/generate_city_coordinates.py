"""Generate persistent city coordinates for all City+State pairs in the dataset.

- Reads `Indian_Climate_Dataset_2024_2025.csv`
- Extracts unique (City, State)
- Uses OpenStreetMap Nominatim to geocode missing pairs
- Persists to `backend/data/city_coordinates.json`

Usage:
  python backend/scripts/generate_city_coordinates.py

Notes:
- Geocodes only missing City+State pairs that are not already in the JSON cache.
- Respects Nominatim usage policy via user-agent and small delay.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Tuple

import pandas as pd

try:
    import requests
except Exception as exc:
    raise RuntimeError(
        "requests is required. Install with: pip install requests"
    ) from exc




ROOT = Path(__file__).resolve().parents[2]
DATASET_PATH = ROOT / "Indian_Climate_Dataset_2024_2025.csv"
CACHE_PATH = ROOT / "backend" / "data" / "city_coordinates.json"


@dataclass(frozen=True)
class Coord:
    lat: float
    lon: float


def _normalize_key(city: str, state: str) -> str:
    return f"{city.strip()}, {state.strip()}"


def load_cache() -> Dict[str, Coord]:
    if not CACHE_PATH.exists():
        return {}
    raw = json.loads(CACHE_PATH.read_text(encoding="utf-8") or "{}")
    out: Dict[str, Coord] = {}
    for k, v in raw.items():
        try:
            out[k] = Coord(lat=float(v["lat"]), lon=float(v["lon"]))
        except Exception:
            continue
    return out


def save_cache(cache: Dict[str, Coord]) -> None:
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    raw = {k: {"lat": c.lat, "lon": c.lon} for k, c in cache.items()}
    CACHE_PATH.write_text(json.dumps(raw, indent=2, sort_keys=True), encoding="utf-8")


def dataset_city_state_pairs() -> pd.DataFrame:
    df = pd.read_csv(DATASET_PATH)
    if "City" not in df.columns or "State" not in df.columns:
        raise ValueError("Dataset must contain City and State columns")
    return df[["City", "State"]].drop_duplicates()


def geocode_missing(pairs: pd.DataFrame, cache: Dict[str, Coord]) -> Tuple[int, int]:
    nominatim_url = "https://nominatim.openstreetmap.org/search"
    headers = {"User-Agent": "ClimateAI-India-DigitalTwin"}



    total = len(pairs)
    missing = 0
    geocoded = 0

    for row in pairs.itertuples(index=False):
        city = str(row.City)

        state = str(row.State)
        key = _normalize_key(city, state)
        if key in cache:
            continue

        missing += 1
        query = f"{city}, {state}, India"
        try:
            resp = requests.get(
                nominatim_url,
                params={
                    "q": query,
                    "format": "json",
                    "limit": 1,
                },
                headers=headers,
                timeout=30,
            )
            if resp.status_code != 200:
                continue
            arr = resp.json()
            if not arr:
                continue
            lat = float(arr[0]["lat"])
            lon = float(arr[0]["lon"])
            cache[key] = Coord(lat=lat, lon=lon)
            geocoded += 1
        except Exception:
            # Skip only if geocoding completely fails; keep cache unchanged.
            pass


        # small delay to respect Nominatim
        time.sleep(1.2)

    return geocoded, missing


def main() -> None:
    pairs = dataset_city_state_pairs()
    cache = load_cache()

    total_cities = len(pairs)
    existing = len(cache)

    # Geocode only missing
    geocoded, missing = geocode_missing(pairs, cache)
    save_cache(cache)

    final = len(cache)

    missing_keys = []
    for row in pairs.itertuples(index=False):
        key = _normalize_key(str(row.City), str(row.State))
        if key not in cache:
            missing_keys.append(key)

    coverage = (final / total_cities * 100.0) if total_cities else 0.0

    report = {
        "total_cities": total_cities,
        "geocoded_this_run": geocoded,
        "missing_after_run": len(missing_keys),
        "coverage_percentage": round(coverage, 2),
        "existing_in_cache_before": existing,
        "missing_at_start": max(0, total_cities - existing),
    }

    print("Coordinate Coverage Report:")
    print(json.dumps(report, indent=2))

    if missing_keys:
        print("Missing keys (City, State) that failed to geocode:")
        # Do not dump dataset rows; keys are the minimal needed identifiers.
        for k in missing_keys[:50]:
            print(" -", k)
        if len(missing_keys) > 50:
            print(f" ... and {len(missing_keys)-50} more")


if __name__ == "__main__":
    main()

