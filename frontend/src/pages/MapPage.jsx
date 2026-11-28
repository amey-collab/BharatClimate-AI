import { useMemo, useState, useEffect, useRef, useCallback } from 'react'
import { MapContainer, TileLayer, CircleMarker, Popup, useMap } from 'react-leaflet'
import 'leaflet/dist/leaflet.css'

// ── Tile layers ───────────────────────────────────────────────────────────────
const TILE_LIGHT = 'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png'
const TILE_DARK  = 'https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png'
const TILE_DARK_ATTR = '© OpenStreetMap © CARTO'
const TILE_LIGHT_ATTR = '© OpenStreetMap'

// ── Colour scales ─────────────────────────────────────────────────────────────
const TEMP_SCALE = [
  { max: 0,        color: '#bfdbfe' },
  { max: 10,       color: '#93c5fd' },
  { max: 18,       color: '#22c55e' },
  { max: 25,       color: '#a3e635' },
  { max: 32,       color: '#facc15' },
  { max: 38,       color: '#f97316' },
  { max: 42,       color: '#ef4444' },
  { max: Infinity, color: '#7f1d1d' },
]

const RAIN_SCALE = [
  { max: 0,        color: '#f0f9ff' },
  { max: 5,        color: '#bae6fd' },
  { max: 15,       color: '#38bdf8' },
  { max: 30,       color: '#0284c7' },
  { max: 60,       color: '#1e3a8a' },
  { max: 100,      color: '#4c1d95' },
  { max: Infinity, color: '#2e1065' },
]

const RISK_SCALE = [
  { max: 20,       color: '#22c55e' },
  { max: 45,       color: '#facc15' },
  { max: Infinity, color: '#ef4444' },
]

function colorFromScale(value, scale) {
  for (const band of scale) {
    if (value <= band.max) return band.color
  }
  return scale[scale.length - 1].color
}

// ── Risk helpers (mirrors backend logic, used for forecast-day risk) ──────────
function riskScore(temp, rain, wind = 0, pressure = 1013) {
  let t = 0
  if (temp <= 0)       t = Math.max(0, 10 - Math.abs(temp) * 0.5)
  else if (temp <= 15) t = (temp / 15) * 25
  else if (temp <= 30) t = 25 + ((temp - 15) / 15) * 40
  else if (temp <= 40) t = 65 + ((temp - 30) / 10) * 25
  else                 t = Math.min(100, 90 + (temp - 40) * 2)

  let r = 0
  if (rain > 0 && rain <= 5)   r = (rain / 5) * 12
  else if (rain <= 20)         r = 12 + ((rain - 5) / 15) * 20
  else if (rain <= 60)         r = 32 + ((rain - 20) / 40) * 35
  else if (rain > 60)          r = Math.min(100, 67 + ((rain - 60) / 40) * 33)

  const w = wind > 10 ? Math.min(100, ((wind - 10) / 30) * 100) : 0
  const p = Math.min(100, (Math.abs(pressure - 1013) / 20) * 100)
  return Math.min(100, 0.50 * t + 0.30 * r + 0.12 * w + 0.08 * p)
}

function riskCategory(score) {
  if (score < 20) return 'Low'
  if (score < 45) return 'Medium'
  return 'High'
}

function getColor(active, layer) {
  if (layer === 'temperature') return colorFromScale(active.temperature ?? 0, TEMP_SCALE)
  if (layer === 'rainfall')    return colorFromScale(active.rainfall    ?? 0, RAIN_SCALE)
  // For risk layer use the computed risk_score of the active (possibly forecast) data
  const score = active.risk_score ?? riskScore(active.temperature ?? 0, active.rainfall ?? 0)
  return colorFromScale(score, RISK_SCALE)
}

// ── Tile-layer swapper (must be inside MapContainer) ──────────────────────────
function TileLayerSwitcher({ dark }) {
  return dark
    ? <TileLayer url={TILE_DARK}  attribution={TILE_DARK_ATTR} />
    : <TileLayer url={TILE_LIGHT} attribution={TILE_LIGHT_ATTR} />
}

// ── Legend ────────────────────────────────────────────────────────────────────
function Legend({ layer }) {
  const items =
    layer === 'temperature' ? [
      { label: '< 10°C',    color: '#93c5fd' },
      { label: '10–18°C',   color: '#22c55e' },
      { label: '18–25°C',   color: '#a3e635' },
      { label: '25–32°C',   color: '#facc15' },
      { label: '32–38°C',   color: '#f97316' },
      { label: '38–42°C',   color: '#ef4444' },
      { label: '> 42°C',    color: '#7f1d1d' },
    ] : layer === 'rainfall' ? [
      { label: '0 mm',       color: '#f0f9ff' },
      { label: '1–5 mm',     color: '#bae6fd' },
      { label: '5–15 mm',    color: '#38bdf8' },
      { label: '15–30 mm',   color: '#0284c7' },
      { label: '30–60 mm',   color: '#1e3a8a' },
      { label: '60–100 mm',  color: '#4c1d95' },
      { label: '> 100 mm',   color: '#2e1065' },
    ] : [
      { label: 'Low (0–20)',     color: '#22c55e' },
      { label: 'Medium (20–45)', color: '#facc15' },
      { label: 'High (45+)',     color: '#ef4444' },
    ]

  return (
    <div className="map-legend">
      <div className="legend-title">
        {layer === 'temperature' ? 'Temperature (°C)'
          : layer === 'rainfall' ? 'Rainfall (mm)'
          : 'Climate Risk Score'}
      </div>
      {items.map(item => (
        <div key={item.label} className="legend-row">
          <span className="legend-dot" style={{ background: item.color }} />
          <span>{item.label}</span>
        </div>
      ))}
    </div>
  )
}

// ── Station detail panel ──────────────────────────────────────────────────────
function StationPanel({ station, selectedName, dayIndex }) {
  if (!station) return (
    <div className="station-panel empty">
      <p>Click a station on the map to see its AI forecast.</p>
    </div>
  )

  const forecast = station.fourteen_day || station.forecast || []
  const day      = forecast[dayIndex - 1]
  const dayRisk  = day ? riskScore(day.temperature, day.rainfall) : null
  const dayRiskCat = dayRisk !== null ? riskCategory(dayRisk) : null

  return (
    <div className="station-panel">
      <div className="station-header">
        <h3>{station.station_name}</h3>
        <span className="station-meta">{station.district} · {station.state}</span>
        <span className="risk-badge" style={{ background: station.risk_color || '#22c55e' }}>
          Now: {station.risk_category} ({(station.risk_score ?? 0).toFixed(1)})
        </span>
      </div>

      {/* Current conditions */}
      <div className="current-block">
        <div className="metric-row">
          <span>Current</span>
          <strong>{(station.temperature ?? 0).toFixed(1)}°C</strong>
          <span>{(station.rainfall ?? 0).toFixed(1)} mm</span>
        </div>
        <div className="metric-sub">
          Wind {(station.wind_speed ?? 0).toFixed(1)} km/h · Pressure {(station.pressure ?? 0).toFixed(0)} hPa
        </div>
      </div>

      {/* Forecast day block — updates with dayIndex */}
      {day ? (
        <div className="forecast-block" key={`fc-${dayIndex}`}>
          <div className="forecast-day-label">
            <span>AI Forecast — Day {dayIndex}</span>
            <span
              className="risk-badge small"
              style={{
                background: dayRiskCat === 'High' ? '#ef4444'
                  : dayRiskCat === 'Medium' ? '#facc15' : '#22c55e',
                color: dayRiskCat === 'Medium' ? '#000' : '#fff',
              }}
            >
              {dayRiskCat} ({dayRisk?.toFixed(1)})
            </span>
          </div>
          <div className="metric-row">
            <strong className="big-temp">{day.temperature.toFixed(1)}°C</strong>
            <span className="rain-val">🌧 {day.rainfall.toFixed(1)} mm</span>
          </div>
          <div className="temp-range">
            Range: {day.temperature_lower.toFixed(1)}°C – {day.temperature_upper.toFixed(1)}°C
          </div>
          <div className="confidence-bar-wrap">
            <div
              className="confidence-bar"
              style={{
                width: `${Math.round(day.confidence * 100)}%`,
                background: day.confidence > 0.7 ? '#22c55e'
                  : day.confidence > 0.55 ? '#facc15' : '#ef4444',
              }}
            />
            <span>Confidence {Math.round(day.confidence * 100)}%</span>
          </div>

          {/* Delta vs current */}
          <div className="delta-row">
            <span className={`delta ${day.temperature - station.temperature > 0 ? 'up' : 'down'}`}>
              {day.temperature - station.temperature > 0 ? '▲' : '▼'} {Math.abs(day.temperature - station.temperature).toFixed(1)}°C vs now
            </span>
            {day.rainfall > 0 && (
              <span className="delta up">🌧 +{day.rainfall.toFixed(1)} mm</span>
            )}
          </div>

          <ul className="reason-list">
            {(day.risk_explanation || []).length > 0
              ? (day.risk_explanation || []).map((r, i) => <li key={i}>{r}</li>)
              : (station.risk_explanation || []).map((r, i) => <li key={i}>{r}</li>)
            }
          </ul>
        </div>
      ) : (
        <div className="forecast-block muted">
          <p>Forecast data loading…</p>
        </div>
      )}

      {/* 14-day temperature sparkline */}
      <div className="spark-header">14-Day Temperature</div>
      <div className="spark-bars">
        {forecast.slice(0, 14).map((d, i) => (
          <div
            key={d.day}
            className={`spark-bar ${i === dayIndex - 1 ? 'active' : ''}`}
            title={`Day ${d.day}: ${d.temperature.toFixed(1)}°C`}
            style={{
              height: `${Math.max(8, Math.min(80, (d.temperature + 10) * 1.5))}px`,
              background: colorFromScale(d.temperature, TEMP_SCALE),
            }}
            onClick={() => {}}
          />
        ))}
      </div>
      <div className="spark-labels">
        {forecast.slice(0, 14).map((d, i) => (
          <span key={d.day} className={i === dayIndex - 1 ? 'active' : ''}>
            {i === 0 || i === 6 || i === 13 ? `D${d.day}` : ''}
          </span>
        ))}
      </div>

      {/* 14-day rainfall sparkline */}
      <div className="spark-header">14-Day Rainfall</div>
      <div className="spark-bars">
        {forecast.slice(0, 14).map((d, i) => (
          <div
            key={d.day}
            className={`spark-bar ${i === dayIndex - 1 ? 'active' : ''}`}
            title={`Day ${d.day}: ${d.rainfall.toFixed(1)} mm`}
            style={{
              height: `${Math.max(4, Math.min(80, d.rainfall * 2.5))}px`,
              background: colorFromScale(d.rainfall, RAIN_SCALE),
            }}
          />
        ))}
      </div>

      {/* 14-day risk sparkline */}
      <div className="spark-header">14-Day Risk Score</div>
      <div className="spark-bars">
        {forecast.slice(0, 14).map((d, i) => {
          const s = riskScore(d.temperature, d.rainfall)
          return (
            <div
              key={d.day}
              className={`spark-bar ${i === dayIndex - 1 ? 'active' : ''}`}
              title={`Day ${d.day}: risk ${s.toFixed(1)}`}
              style={{
                height: `${Math.max(4, Math.min(80, s * 0.8))}px`,
                background: colorFromScale(s, RISK_SCALE),
              }}
            />
          )
        })}
      </div>

      {station.model_used && (
        <div className="model-badge">
          {station.model_used === 'lstm' ? '🧠 LSTM AI Model' : '📐 Heuristic Fallback'}
          {station.metrics?.temperature && ` · R² ${station.metrics.temperature.r2.toFixed(2)}`}
        </div>
      )}
    </div>
  )
}

// ── Transition overlay ────────────────────────────────────────────────────────
function DayTransitionOverlay({ visible, dayIndex }) {
  if (!visible) return null
  return (
    <div className="day-transition-overlay">
      <div className="day-transition-inner">
        <div className="spinner small" />
        <span>Day {dayIndex} forecast</span>
      </div>
    </div>
  )
}

// ── Main MapPage ──────────────────────────────────────────────────────────────
export default function MapPage({
  cities, forecastCities,
  selectedName, selectedStation, onSelectStation,
  dayIndex, setDayIndex,
  layer, setLayer,
  forecastMode, setForecastMode,
  query, setQuery,
  stateFilter, setStateFilter,
}) {
  const [darkMap,      setDarkMap]      = useState(true)
  const [transitioning, setTransitioning] = useState(false)
  const transitionTimer = useRef(null)

  // Show brief transition animation whenever dayIndex or layer changes in forecast mode
  const prevDayRef = useRef(dayIndex)
  useEffect(() => {
    if (!forecastMode) return
    if (prevDayRef.current === dayIndex) return
    prevDayRef.current = dayIndex

    setTransitioning(true)
    clearTimeout(transitionTimer.current)
    transitionTimer.current = setTimeout(() => setTransitioning(false), 500)
    return () => clearTimeout(transitionTimer.current)
  }, [dayIndex, forecastMode])

  const source    = forecastMode && forecastCities.length ? forecastCities : cities
  const stateList = useMemo(() => ['All', ...new Set(source.map(c => c.state))].sort(), [source])

  const filtered = useMemo(() => {
    const q = query.toLowerCase()
    return source.filter(c => {
      const matchQ = !q || c.station_name?.toLowerCase().includes(q) || c.state?.toLowerCase().includes(q)
      const matchS = stateFilter === 'All' || c.state === stateFilter
      return matchQ && matchS
    })
  }, [source, query, stateFilter])

  // Compute active (day-specific) data for each station
  // KEY INSIGHT: we derive a fresh computed object per station per dayIndex
  // so React sees new values and re-renders the CircleMarker colors
  const stationDisplayData = useMemo(() => {
    return filtered.map(entry => {
      if (forecastMode && entry.forecast && entry.forecast.length > 0) {
        const fc = entry.forecast[Math.min(dayIndex - 1, entry.forecast.length - 1)]
        if (fc) {
          const score = riskScore(
            fc.temperature ?? entry.temperature,
            fc.rainfall    ?? entry.rainfall,
            entry.wind_speed ?? 0,
            entry.pressure   ?? 1013,
          )
          return {
            ...entry,
            // Override with forecast values for this day
            temperature:   fc.temperature   ?? entry.temperature,
            rainfall:      fc.rainfall      ?? entry.rainfall,
            risk_score:    score,
            risk_category: riskCategory(score),
            wind_speed:    fc.wind_speed    ?? entry.wind_speed,
            pressure:      fc.pressure      ?? entry.pressure,
            confidence:    fc.confidence,
            _day: dayIndex,  // force React to see a change
          }
        }
      }
      return { ...entry, _day: 0 }
    })
  }, [filtered, forecastMode, dayIndex])

  const handleDayChange = useCallback((d) => {
    setDayIndex(d)
  }, [setDayIndex])

  return (
    <div className="map-page">

      {/* ── Controls bar ─────────────────────────────────────────────────── */}
      <div className="map-controls">
        <div className="controls-left">
          <input
            className="ctrl-input"
            value={query}
            onChange={e => setQuery(e.target.value)}
            placeholder="Search station…"
          />
          <select className="ctrl-select" value={stateFilter} onChange={e => setStateFilter(e.target.value)}>
            {stateList.map(s => <option key={s}>{s}</option>)}
          </select>
          <select className="ctrl-select" value={layer} onChange={e => setLayer(e.target.value)}>
            <option value="risk">Climate Risk</option>
            <option value="temperature">Temperature</option>
            <option value="rainfall">Rainfall</option>
          </select>
        </div>

        <div className="controls-center">
          <button
            className={`toggle-btn ${forecastMode ? 'on' : ''}`}
            onClick={() => setForecastMode(f => !f)}
          >
            {forecastMode ? '🔮 Forecast Mode ON' : '📡 Current Mode'}
          </button>

          {forecastMode && (
            <div className="day-strip">
              {[1, 2, 3, 4, 5, 6, 7, 10, 14].map(d => (
                <button
                  key={d}
                  className={`day-chip ${dayIndex === d ? 'active' : ''}`}
                  onClick={() => handleDayChange(d)}
                >
                  Day {d}
                </button>
              ))}
            </div>
          )}
        </div>

        <div className="controls-right">
          {/* Dark map toggle */}
          <button
            className={`dark-map-btn ${darkMap ? 'active' : ''}`}
            onClick={() => setDarkMap(d => !d)}
            title="Toggle dark map"
          >
            {darkMap ? '🌑 Dark Map' : '🌍 Light Map'}
          </button>

          <span className="station-count">{filtered.length} stations</span>
          {forecastMode && forecastCities.length === 0 && (
            <span className="loading-pulse small">Loading AI forecasts…</span>
          )}
        </div>
      </div>

      {/* ── Time slider ──────────────────────────────────────────────────── */}
      {forecastMode && (
        <div className="time-slider-bar">
          <span>Day 1</span>
          <input
            type="range" min="1" max="14" value={dayIndex}
            onChange={e => handleDayChange(Number(e.target.value))}
            className="time-slider"
          />
          <span>Day 14</span>
          <strong className="day-label">→ Day {dayIndex} AI Forecast</strong>
          {transitioning && (
            <span className="transition-pill">
              <span className="spinner-tiny" /> Updating map…
            </span>
          )}
        </div>
      )}

      <div className="map-body">

        {/* ── Map ──────────────────────────────────────────────────────── */}
        <div className="map-container-wrap">
          <MapContainer
            center={[22.5, 80.0]}
            zoom={5}
            style={{ height: '100%', width: '100%' }}
            zoomControl={true}
          >
            <TileLayerSwitcher dark={darkMap} />

            {stationDisplayData.map(entry => {
              const lat = entry.latitude ?? entry.lat
              const lon = entry.longitude ?? entry.lon
              if (!lat || !lon) return null

              const color   = getColor(entry, layer)
              const isSelected = selectedName === entry.station_name
              const radius  = isSelected ? 14 : 8

              return (
                <CircleMarker
                  // KEY includes _day + layer so React re-renders on every day/layer change
                  key={`${entry.station_name}-${entry._day}-${layer}`}
                  center={[lat, lon]}
                  radius={radius}
                  pathOptions={{
                    fillColor:   color,
                    color:       isSelected ? '#ffffff' : color,
                    weight:      isSelected ? 3 : 1,
                    fillOpacity: isSelected ? 1.0 : 0.85,
                    opacity:     1,
                  }}
                  eventHandlers={{ click: () => onSelectStation(entry.station_name) }}
                >
                  <Popup>
                    <div className="popup-inner">
                      <strong>{entry.station_name}</strong>
                      <span>{entry.district}, {entry.state}</span>
                      <div className="popup-grid">
                        <span>🌡 {(entry.temperature ?? 0).toFixed(1)}°C</span>
                        <span>🌧 {(entry.rainfall ?? 0).toFixed(1)} mm</span>
                        <span>💨 {(entry.wind_speed ?? 0).toFixed(1)} km/h</span>
                        <span>⚡ Risk: {entry.risk_category}</span>
                      </div>
                      {forecastMode && <em>Day {dayIndex} AI Forecast</em>}
                    </div>
                  </Popup>
                </CircleMarker>
              )
            })}
          </MapContainer>

          <Legend layer={layer} />
          <DayTransitionOverlay visible={transitioning} dayIndex={dayIndex} />
        </div>

        {/* ── Station detail panel ─────────────────────────────────────── */}
        <StationPanel
          station={selectedStation}
          selectedName={selectedName}
          dayIndex={dayIndex}
        />
      </div>
    </div>
  )
}
