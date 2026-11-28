# TODO - Fix backend hanging requests

## Step 1
- Inspect backend API and services for blocking operations.
- Identify that `data_service.get_clean_dataframe()` triggers full XLSX read + cleaning on first request.

## Step 2 (planned)
- Refactor `backend/app/services/data_service.py` to load a lightweight “latest per station” snapshot instead of cleaning the full dataset.
- Provide fast helper functions used by routes: `get_all_cities()`, `get_all_states()`, `get_city_records()`, `get_latest_record()`, and dashboard/analytics helpers.

## Step 3
- Re-run Uvicorn and verify with short-timeout curl checks:
  - `/health`
  - `/api/dashboard-summary`
  - `/api/cities`
  - `/api/alerts`
  - `/api/analytics`
  - `/api/heatmaps`

## Step 4
- If still hanging, isolate remaining blocking endpoints and apply similar caching/lazy-loading fixes.

