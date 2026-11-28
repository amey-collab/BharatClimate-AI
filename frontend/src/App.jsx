import { useEffect, useRef, useState, useCallback } from 'react'
import axios from 'axios'
import { BrowserRouter as Router, Routes, Route, NavLink } from 'react-router-dom'
import {
  Chart as ChartJS,
  CategoryScale, LinearScale, PointElement,
  LineElement, BarElement, Tooltip, Legend, Filler,
} from 'chart.js'

import MapPage      from './pages/MapPage'
import DashboardPage from './pages/DashboardPage'
import AlertsPage   from './pages/AlertsPage'
import ReportsPage  from './pages/ReportsPage'
import AboutPage    from './pages/AboutPage'
import './App.css'

ChartJS.register(
  CategoryScale, LinearScale, PointElement,
  LineElement, BarElement, Tooltip, Legend, Filler,
)

const API_BASE = import.meta.env.VITE_API_BASE || '/api'
const api = axios.create({ baseURL: API_BASE, timeout: 30000 })

// ─────────────────────────────────────────────────────────────────────────────

export default function App() {
  const [phase, setPhase]           = useState('loading')   // loading | ready | error
  const [loadMsg, setLoadMsg]       = useState('Connecting to ClimateAI...')
  const [summary, setSummary]       = useState(null)
  const [analytics, setAnalytics]   = useState(null)
  const [alerts, setAlerts]         = useState([])
  const [cities, setCities]         = useState([])          // current snapshot (no forecast)
  const [forecastCities, setForecastCities] = useState([])  // all-station 14-day forecasts
  const [selectedStation, setSelectedStation] = useState(null)  // full predict payload
  const [selectedName, setSelectedName]       = useState('')

  // Map UI state (lifted so nav doesn't lose it)
  const [dayIndex,     setDayIndex]     = useState(1)
  const [layer,        setLayer]        = useState('risk')
  const [forecastMode, setForecastMode] = useState(false)
  const [query,        setQuery]        = useState('')
  const [stateFilter,  setStateFilter]  = useState('All')

  const forecastLoadedRef = useRef(false)

  // ── Initial data load ────────────────────────────────────────────────────
  useEffect(() => {
    let alive = true

    const init = async () => {
      try {
        setLoadMsg('Loading station data...')
        const [summaryRes, citiesRes, alertsRes, analyticsRes] = await Promise.all([
          api.get('/dashboard-summary'),
          api.get('/cities'),
          api.get('/alerts'),
          api.get('/analytics'),
        ])
        if (!alive) return

        setSummary(summaryRes.data)
        setAnalytics(analyticsRes.data)
        setAlerts(alertsRes.data)

        const cityList = citiesRes.data
        setCities(cityList)
        if (cityList.length && !selectedName) {
          setSelectedName(cityList[0].station_name)
        }

        setPhase('ready')
        setLoadMsg('')
      } catch (err) {
        if (!alive) return
        setPhase('error')
        setLoadMsg('Cannot reach the backend. Make sure uvicorn is running on port 8000.')
      }
    }

    init()
    return () => { alive = false }
  }, [])

  // ── Load all-city forecasts (background, after first render) ─────────────
  useEffect(() => {
    if (phase !== 'ready' || forecastLoadedRef.current) return
    forecastLoadedRef.current = true

    api.get('/forecast-cities', { params: { days: 14, limit: 200 }, timeout: 120000 })
      .then(res => setForecastCities(res.data))
      .catch(err => console.warn('[App] forecast-cities failed:', err.message))
  }, [phase])

  // ── Load selected station forecast ───────────────────────────────────────
  const loadStation = useCallback((name) => {
    if (!name || name === selectedName) return
    setSelectedName(name)
    api.post('/predict', { station_name: name, days: 14 })
      .then(res => setSelectedStation(res.data))
      .catch(() => setSelectedStation(null))
  }, [selectedName])

  // Trigger initial station load once cities are ready
  useEffect(() => {
    if (selectedName && !selectedStation) {
      api.post('/predict', { station_name: selectedName, days: 14 })
        .then(res => setSelectedStation(res.data))
        .catch(() => setSelectedStation(null))
    }
  }, [selectedName])

  // ── Render states ─────────────────────────────────────────────────────────
  if (phase === 'loading') {
    return (
      <div className="splash">
        <div className="splash-inner">
          <div className="spinner" />
          <h2>ClimateAI India</h2>
          <p className="eyebrow">Climate Intelligence Platform</p>
          <p className="splash-msg">{loadMsg}</p>
        </div>
      </div>
    )
  }

  if (phase === 'error') {
    return (
      <div className="splash error">
        <div className="splash-inner">
          <div className="error-icon">⚠</div>
          <h2>Backend Unavailable</h2>
          <p>{loadMsg}</p>
          <code>uvicorn app.main:app --reload</code>
        </div>
      </div>
    )
  }

  // ── Main app ──────────────────────────────────────────────────────────────
  return (
    <Router>
      <div className="app-shell">
        <header className="top-nav">
          <div className="brand">
            <span className="eyebrow">Climate Intelligence</span>
            <h1>ClimateAI <span className="accent">India</span></h1>
          </div>
          <nav className="nav-links">
            <NavLink to="/"         end>Map</NavLink>
            <NavLink to="/dashboard">Dashboard</NavLink>
            <NavLink to="/alerts">Alerts</NavLink>
            <NavLink to="/reports">Reports</NavLink>
            <NavLink to="/about">About</NavLink>
          </nav>
          <div className="nav-actions">
            {forecastCities.length > 0
              ? <span className="badge green">AI Forecasts Ready · {forecastCities.length} stations</span>
              : <span className="badge loading-pulse">Loading forecasts…</span>
            }
          </div>
        </header>

        <Routes>
          <Route path="/" element={
            <MapPage
              cities={cities}
              forecastCities={forecastCities}
              selectedName={selectedName}
              selectedStation={selectedStation}
              onSelectStation={loadStation}
              dayIndex={dayIndex}        setDayIndex={setDayIndex}
              layer={layer}             setLayer={setLayer}
              forecastMode={forecastMode} setForecastMode={setForecastMode}
              query={query}             setQuery={setQuery}
              stateFilter={stateFilter} setStateFilter={setStateFilter}
            />
          } />
          <Route path="/dashboard" element={
            <DashboardPage
              summary={summary}
              analytics={analytics}
              station={selectedStation}
              selectedName={selectedName}
              cities={cities}
              onSelectStation={loadStation}
            />
          } />
          <Route path="/alerts" element={
            <AlertsPage alerts={alerts} onSelectStation={loadStation} />
          } />
          <Route path="/reports" element={
            <ReportsPage
              summary={summary}
              analytics={analytics}
              alerts={alerts}
              station={selectedStation}
              selectedName={selectedName}
            />
          } />
          <Route path="/about" element={<AboutPage />} />
        </Routes>
      </div>
    </Router>
  )
}
