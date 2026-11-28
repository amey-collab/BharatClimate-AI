import { Line, Bar } from 'react-chartjs-2'

const chartOpts = (title) => ({
  responsive: true,
  plugins: { legend: { labels: { color: '#cbd5e1' } } },
  scales: {
    x: { ticks: { color: '#94a3b8' }, grid: { color: 'rgba(255,255,255,0.06)' } },
    y: { ticks: { color: '#94a3b8' }, grid: { color: 'rgba(255,255,255,0.06)' } },
  },
})

export default function DashboardPage({ summary, analytics, station, selectedName, cities, onSelectStation }) {
  if (!summary) return <div className="panel"><p>Loading summary…</p></div>

  const forecast = station?.fourteen_day || station?.forecast || []
  const labels   = forecast.map(d => `Day ${d.day}`)

  const tempData = {
    labels,
    datasets: [
      {
        label: 'Upper Bound',
        data: forecast.map(d => d.temperature_upper),
        borderColor: 'rgba(239,68,68,0.4)',
        backgroundColor: 'rgba(239,68,68,0.08)',
        fill: '+1', tension: 0.3, pointRadius: 0,
      },
      {
        label: 'Temperature (°C)',
        data: forecast.map(d => d.temperature),
        borderColor: '#f97316',
        backgroundColor: 'rgba(249,115,22,0.15)',
        fill: false, tension: 0.3,
      },
      {
        label: 'Lower Bound',
        data: forecast.map(d => d.temperature_lower),
        borderColor: 'rgba(56,189,248,0.4)',
        backgroundColor: 'rgba(56,189,248,0.08)',
        fill: '-1', tension: 0.3, pointRadius: 0,
      },
    ],
  }

  const rainData = {
    labels,
    datasets: [{
      label: 'Rainfall (mm)',
      data: forecast.map(d => d.rainfall),
      backgroundColor: forecast.map(d =>
        d.rainfall > 50 ? '#7e22ce' : d.rainfall > 20 ? '#2563eb' : '#38bdf8'
      ),
    }],
  }

  const confData = {
    labels,
    datasets: [{
      label: 'Model Confidence',
      data: forecast.map(d => Math.round(d.confidence * 100)),
      borderColor: '#22c55e',
      backgroundColor: 'rgba(34,197,94,0.12)',
      fill: true, tension: 0.4,
    }],
  }

  return (
    <div className="dashboard-page">
      {/* KPI row */}
      <div className="kpi-grid">
        <div className="kpi-card">
          <span>Stations Monitored</span>
          <strong>{summary.total_stations}</strong>
        </div>
        <div className="kpi-card">
          <span>Avg Temperature</span>
          <strong>{(summary.average_temperature ?? 0).toFixed(1)}°C</strong>
        </div>
        <div className="kpi-card">
          <span>Avg Rainfall</span>
          <strong>{(summary.average_rainfall ?? 0).toFixed(1)} mm</strong>
        </div>
        <div className="kpi-card">
          <span>Avg Wind</span>
          <strong>{(summary.average_wind_speed ?? 0).toFixed(1)} km/h</strong>
        </div>
        <div className="kpi-card highlight">
          <span>High Risk Stations</span>
          <strong>{summary.high_risk_cities}</strong>
        </div>
        <div className="kpi-card alert-card">
          <span>Active Alerts</span>
          <strong>{summary.total_alerts}</strong>
        </div>
      </div>

      {/* Station selector + charts */}
      <div className="dash-section-title">
        Forecast for: <select
          className="ctrl-select inline"
          value={selectedName}
          onChange={e => onSelectStation(e.target.value)}
        >
          {cities.map(c => <option key={c.station_name} value={c.station_name}>{c.station_name}</option>)}
        </select>
        {station?.model_used && (
          <span className={`badge ${station.model_used === 'lstm' ? 'green' : 'yellow'}`}>
            {station.model_used === 'lstm' ? 'LSTM AI Model' : 'Heuristic Fallback'}
          </span>
        )}
      </div>

      <div className="dash-charts-grid">
        <div className="panel">
          <div className="panel-header"><h3>Temperature Forecast with Confidence Bounds</h3></div>
          {forecast.length ? <Line data={tempData} options={chartOpts()} /> : <p className="muted">Select a station</p>}
        </div>
        <div className="panel">
          <div className="panel-header"><h3>Rainfall Forecast</h3></div>
          {forecast.length ? <Bar data={rainData} options={chartOpts()} /> : <p className="muted">Select a station</p>}
        </div>
        <div className="panel">
          <div className="panel-header"><h3>AI Model Confidence (%)</h3></div>
          {forecast.length ? <Line data={confData} options={chartOpts()} /> : <p className="muted">Select a station</p>}
        </div>

        <div className="panel">
          <div className="panel-header"><h3>Hottest Stations Right Now</h3></div>
          <ul className="rank-list">
            {(analytics?.top_hottest_cities ?? []).map((c, i) => (
              <li key={c.station_name} onClick={() => onSelectStation(c.station_name)} className="rank-item">
                <span className="rank-num">{i + 1}</span>
                <span className="rank-name">{c.station_name}</span>
                <span className="rank-state">{c.state}</span>
                <span className="rank-val temp">{c.temperature.toFixed(1)}°C</span>
              </li>
            ))}
          </ul>
        </div>

        <div className="panel">
          <div className="panel-header"><h3>Highest Rainfall Stations</h3></div>
          <ul className="rank-list">
            {(analytics?.top_rainfall_cities ?? []).map((c, i) => (
              <li key={c.station_name} onClick={() => onSelectStation(c.station_name)} className="rank-item">
                <span className="rank-num">{i + 1}</span>
                <span className="rank-name">{c.station_name}</span>
                <span className="rank-state">{c.state}</span>
                <span className="rank-val rain">{c.rainfall.toFixed(1)} mm</span>
              </li>
            ))}
          </ul>
        </div>

        <div className="panel">
          <div className="panel-header"><h3>Highest Risk Stations</h3></div>
          <ul className="rank-list">
            {(analytics?.highest_risk_cities ?? []).map((c, i) => (
              <li key={c.station_name} onClick={() => onSelectStation(c.station_name)} className="rank-item">
                <span className="rank-num">{i + 1}</span>
                <span className="rank-name">{c.station_name}</span>
                <span className="rank-state">{c.state}</span>
                  <span className={`rank-val risk ${(c.risk_category || '').toLowerCase()}`}>
                  {(c.risk_score ?? 0).toFixed(1)} · {c.risk_category}
                </span>
              </li>
            ))}
          </ul>
        </div>
      </div>

      {/* State table */}
      {analytics?.state_summary?.length > 0 && (
        <div className="panel state-table-wrap">
          <div className="panel-header"><h3>State-Level Climate Summary</h3></div>
          <table className="state-table">
            <thead>
              <tr><th>State</th><th>Stations</th><th>Avg Temp</th><th>Avg Rain</th><th>Risk</th></tr>
            </thead>
            <tbody>
              {analytics.state_summary.map(s => (
                <tr key={s.state}>
                  <td>{s.state}</td>
                  <td>{s.station_count}</td>
                  <td>{s.avg_temp.toFixed(1)}°C</td>
                  <td>{s.avg_rain.toFixed(1)} mm</td>
                  <td>
                    <span className={`risk-pill ${(s.risk_category || '').toLowerCase()}`}>
                      {s.risk_category}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
