# ClimateAI India

<div align="center">

**AI-powered climate intelligence and digital-twin visualization for India**

Monitor weather stations, explore climate patterns, generate short-term forecasts, assess environmental risk, and review weather alerts from one interactive dashboard.

</div>

ClimateAI India is a full-stack climate analytics platform built to turn historical Indian weather data into actionable insights. It combines a TensorFlow LSTM forecasting engine, a FastAPI analytics API, an SQLite-backed alert system, and a React/Leaflet dashboard.

The platform can display current station conditions, show 14-day temperature and rainfall forecasts, calculate composite climate-risk scores, animate forecast states across an India map, and generate downloadable PDF reports.

> The project is intended for climate research, demonstrations, education, and decision-support prototyping. Forecast outputs must not be treated as official meteorological warnings.

## Key capabilities

- **14-day station forecasting** for temperature and rainfall
- **Temperature and rainfall LSTM models** with a historical-data heuristic fallback
- **Interactive India climate map** with temperature, rainfall, and risk map layers
- **Station-level analysis** for 400+ weather stations
- **Composite risk engine** based on temperature, rainfall, wind, and pressure
- **Automatic heat, rain, wind, and pressure alerts**
- **Dashboard analytics** for national averages and high-risk locations
- **Forecast confidence intervals** that widen as the horizon increases
- **PDF report generation** from the React interface
- **REST API documentation** with Swagger and ReDoc
- **30-minute forecast caching** for faster repeated requests

## How it works

1. Historical observations are loaded from the preprocessed station-history CSV.
2. The backend calculates current summaries and a 0–100 composite risk score.
3. Time-series sequences are passed to the trained TensorFlow LSTM models.
4. If TensorFlow or the model files are unavailable, the backend uses a robust heuristic forecast.
5. Forecast records are enriched with confidence bounds and risk explanations.
6. React and Leaflet visualize station data, map layers, trends, alerts, and reports.

## Technology stack

| Area | Technologies |
|---|---|
| Frontend | React 19, Vite, React Router, Axios, Chart.js, Leaflet |
| Backend | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Machine learning | TensorFlow/Keras LSTM, NumPy, Pandas, scikit-learn |
| Database | SQLite with SQLAlchemy |
| Data | Excel source data and preprocessed CSV station history |
| Deployment | Docker and Docker Compose |

## Dataset

The original dataset is [india_weather_rainfall_data.xlsx](india_weather_rainfall_data.xlsx).

- Approximately **970,339** historical observations
- **406** weather stations
- Coverage from **2015 to 2025**
- Average, minimum, and maximum temperature
- Rainfall
- Wind speed
- Atmospheric pressure
- Elevation
- Station coordinates and state information

The application runtime uses [backend/data/stations_history.csv](backend/data/stations_history.csv), avoiding repeated loading of the large Excel workbook. The Excel file remains the source for offline data preparation and model training.

## Forecast models

The included trained artifacts are stored in [models/](models/):

- `temperature_model.keras`
- `rainfall_model.keras`
- `feature_scaler.pkl`
- `model_metrics.json`

Model metrics recorded in the project:

| Target | MAE | RMSE | R² |
|---|---:|---:|---:|
| Temperature | 1.5429 | 1.8732 | 0.8991 |
| Rainfall | 3.7732 | 10.1584 | 0.3138 |

The models use 30-day sequences. Engineered inputs include seasonal sine/cosine features, rolling temperature and rainfall averages, and lagged values. The rainfall model has lower predictive R² because rainfall is highly variable and intermittent.

If an artifact cannot be loaded, the API transparently falls back to a station-history-based heuristic forecast rather than failing the request.

## Project structure

```text
ClimateAI India/
├── backend/
│   ├── app/
│   │   ├── api/routes.py          # REST API endpoints
│   │   ├── services/
│   │   │   ├── data_service.py    # Dataset access and risk engine
│   │   │   ├── ml_service.py      # LSTM and heuristic forecasts
│   │   │   └── data_summary_report.py
│   │   ├── database.py            # SQLAlchemy/SQLite setup
│   │   └── main.py                # FastAPI application
│   ├── data/stations_history.csv
│   ├── scripts/
│   └── requirements.txt
├── frontend/
│   └── src/
│       ├── pages/                 # Dashboard, map, alerts, reports, about
│       ├── App.jsx                # API state and application routes
│       └── App.css
├── models/                        # Trained model artifacts and metrics
├── india_weather_rainfall_data.xlsx
└── docker-compose.yml
```

## Getting started

### Prerequisites

- Python 3.11 or later
- Node.js 20 or later
- npm
- Docker and Docker Compose (optional)

### 1. Start the backend

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

The API will be available at:

- API root: http://localhost:8000/
- Health check: http://localhost:8000/health
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

### 2. Start the frontend

Open a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:5173.

By default, the frontend calls relative `/api` routes. To configure an explicit API URL, create `frontend/.env.local`:

```env
VITE_API_BASE=http://localhost:8000/api
```

Restart Vite after changing this value.

### 3. Run with Docker

From the repository root:

```powershell
docker compose up --build
```

- Frontend: http://localhost:5173
- Backend: http://localhost:8000

The backend container itself listens on port 8000, as defined by `backend/Dockerfile`.

## API overview

All application data endpoints are prefixed with `/api`.

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/health` | Backend health check |
| `GET` | `/api/` | API version and model availability |
| `GET` | `/api/cities` | List weather stations |
| `GET` | `/api/states` | List available states |
| `GET` | `/api/dashboard-summary` | National dashboard summary |
| `GET` | `/api/analytics` | Historical analytics and trends |
| `GET` | `/api/alerts` | Stored climate alerts |
| `GET` | `/api/forecast/{city}` | 14-day forecast for one station |
| `POST` | `/api/predict` | 7-day and 14-day station forecast payload |
| `GET` | `/api/risk/{city}?day=7` | Risk score for a station and forecast day |
| `GET` | `/api/forecast-cities?days=14&limit=50` | Multi-station forecast snapshot |
| `GET` | `/api/heatmap-snapshot` | Fast station snapshot for map initialization |
| `GET` | `/api/model-info` | Model availability and metrics |
| `GET` | `/api/cache-clear` | Clear server-side in-process caches |

Example:

```powershell
curl "http://localhost:8000/api/predict" -Method POST -Headers @{ "Content-Type" = "application/json" } -Body '{"station_name":"Mumbai","days":14}'
```

## Development

### Frontend checks

```powershell
cd frontend
npm run lint
npm run build
```

### Backend validation

```powershell
cd backend
python -m compileall app
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Then check `http://localhost:8000/health` and `http://localhost:8000/docs`.

## Configuration and persistence

- SQLite databases are created in `backend/` unless overridden by application configuration.
- Forecast responses are cached in memory for 30 minutes.
- Alerts are seeded once from the calculated forecast data when the alerts table is empty.
- Backend startup creates missing SQLAlchemy tables automatically.
- TensorFlow loading is lazy and falls back to heuristic forecasting if unavailable.

## Limitations

- Historical data is used in place of a live weather feed.
- Forecast accuracy varies by station and weather variable.
- Rainfall remains difficult to predict and should be interpreted cautiously.
- Risk scores are an educational composite indicator, not an official hazard classification.
