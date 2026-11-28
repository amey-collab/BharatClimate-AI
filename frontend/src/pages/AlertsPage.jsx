const SEVERITY_COLOR = {
  Critical: '#ef4444',
  High:     '#f97316',
  Medium:   '#facc15',
  Low:      '#22c55e',
}

const TYPE_ICON = {
  'Heatwave':        '🔥',
  'Heavy Rain':      '🌧',
  'Extreme Weather': '⛈',
  'Cold Wave':       '❄',
}

export default function AlertsPage({ alerts, onSelectStation }) {
  const critical = alerts.filter(a => a.severity === 'Critical')
  const others   = alerts.filter(a => a.severity !== 'Critical')
  const sorted   = [...critical, ...others]

  if (!alerts.length) {
    return (
      <div className="panel">
        <div className="panel-header"><h3>Predictive Alert Feed</h3></div>
        <p className="muted">No active alerts.</p>
      </div>
    )
  }

  return (
    <div className="alerts-page">
      <div className="alerts-header">
        <h2>Predictive Alert Feed</h2>
        <div className="alert-counts">
          <span className="badge red">{critical.length} Critical</span>
          <span className="badge orange">{others.length} High / Other</span>
          <span className="badge grey">{alerts.length} Total</span>
        </div>
      </div>

      <div className="alert-grid">
        {sorted.map((a, idx) => (
          <div
            key={a.id || idx}
            className="alert-card"
            style={{ borderLeft: `4px solid ${SEVERITY_COLOR[a.severity] || '#f97316'}` }}
            onClick={() => onSelectStation && onSelectStation(a.city || a.station_name)}
          >
            <div className="alert-top">
              <span className="alert-icon">{TYPE_ICON[a.alert_type] || '⚠'}</span>
              <span className="alert-type">{a.alert_type}</span>
              <span
                className="alert-severity"
                style={{ color: SEVERITY_COLOR[a.severity] || '#f97316' }}
              >
                {a.severity}
              </span>
            </div>
            <div className="alert-station">
              <strong>{a.city || a.station_name}</strong>
              <span className="muted"> · {a.state}</span>
            </div>
            <p className="alert-msg">{a.message}</p>
            <div className="alert-meta">
              <span>Day {a.forecast_day}</span>
              <span>Probability: {Math.round((a.probability || 0) * 100)}%</span>
              <span>Impact: {a.impact_level}</span>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
