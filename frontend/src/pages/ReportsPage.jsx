import { jsPDF } from 'jspdf'

export default function ReportsPage({ summary, analytics, alerts, station, selectedName }) {
  const forecast = station?.fourteen_day || station?.forecast || []

  const downloadPDF = () => {
    const doc = new jsPDF()
    const ts  = new Date().toLocaleString()

    doc.setFillColor(6, 21, 40)
    doc.rect(0, 0, 210, 297, 'F')
    doc.setTextColor(229, 238, 252)

    doc.setFontSize(20)
    doc.setFont('helvetica', 'bold')
    doc.text('ClimateAI India', 14, 20)

    doc.setFontSize(11)
    doc.setFont('helvetica', 'normal')
    doc.setTextColor(249, 115, 22)
    doc.text('Climate Intelligence Platform — AI Forecast Report', 14, 28)

    doc.setTextColor(150, 170, 200)
    doc.text(`Generated: ${ts}`, 14, 36)

    // Summary block
    doc.setTextColor(229, 238, 252)
    doc.setFontSize(13)
    doc.setFont('helvetica', 'bold')
    doc.text('National Climate Summary', 14, 50)
    doc.setFont('helvetica', 'normal')
    doc.setFontSize(10)
    if (summary) {
      doc.text(`Stations Monitored:     ${summary.total_stations}`, 14, 60)
      doc.text(`Avg Temperature:        ${(summary.average_temperature ?? 0).toFixed(1)} °C`, 14, 68)
      doc.text(`Avg Rainfall:           ${(summary.average_rainfall ?? 0).toFixed(1)} mm`, 14, 76)
      doc.text(`High Risk Stations:     ${summary.high_risk_cities}`, 14, 84)
      doc.text(`Active Alerts:          ${summary.total_alerts}`, 14, 92)
    }

    // Station forecast
    if (selectedName && forecast.length) {
      doc.setFontSize(13)
      doc.setFont('helvetica', 'bold')
      doc.text(`AI Forecast — ${selectedName}`, 14, 108)
      doc.setFontSize(9)
      doc.setFont('helvetica', 'normal')
      doc.setTextColor(150, 170, 200)
      doc.text('Day  Temperature    Lower – Upper       Rainfall    Confidence', 14, 116)
      doc.setTextColor(229, 238, 252)

      forecast.slice(0, 14).forEach((d, i) => {
        const y = 124 + i * 7
        doc.text(
          `D${String(d.day).padStart(2)} ${String(d.temperature.toFixed(1)).padStart(7)}°C   ` +
          `${d.temperature_lower.toFixed(1)} – ${d.temperature_upper.toFixed(1)}°C   ` +
          `${String(d.rainfall.toFixed(1)).padStart(6)} mm   ${Math.round(d.confidence * 100)}%`,
          14, y,
        )
      })
    }

    // Alerts summary
    const startY = selectedName && forecast.length ? 230 : 110
    doc.setFontSize(13)
    doc.setFont('helvetica', 'bold')
    doc.text('Active Alerts (Top 8)', 14, startY)
    doc.setFontSize(9)
    doc.setFont('helvetica', 'normal')
    alerts.slice(0, 8).forEach((a, i) => {
      const y = startY + 10 + i * 7
      if (y > 285) return
      doc.text(
        `${a.city || a.station_name} [${a.state}] — ${a.alert_type} · ${a.severity} · Day ${a.forecast_day} · ${Math.round((a.probability || 0) * 100)}%`,
        14, y,
      )
    })

    doc.save(`climateai_india_report_${Date.now()}.pdf`)
  }

  return (
    <div className="reports-page">
      <div className="panel report-panel">
        <div className="panel-header">
          <h3>AI Climate Intelligence Report</h3>
        </div>
        <p className="muted">
          Generates a PDF with national summary, AI forecast for the selected station, and top alerts.
        </p>

        <div className="report-preview">
          <div className="preview-section">
            <h4>Included Sections</h4>
            <ul>
              <li>✅ National climate summary ({summary?.total_stations} stations)</li>
              <li>✅ 14-day AI forecast for <strong>{selectedName || '—'}</strong></li>
              <li>✅ {alerts.length} active predictive alerts</li>
              <li>✅ Timestamp &amp; model attribution</li>
            </ul>
          </div>
          {forecast.length > 0 && (
            <div className="preview-section">
              <h4>Forecast Preview — {selectedName}</h4>
              <table className="state-table">
                <thead>
                  <tr><th>Day</th><th>Temp</th><th>Range</th><th>Rain</th><th>Conf</th></tr>
                </thead>
                <tbody>
                  {forecast.slice(0, 7).map(d => (
                    <tr key={d.day}>
                      <td>Day {d.day}</td>
                      <td>{d.temperature.toFixed(1)}°C</td>
                      <td>{d.temperature_lower.toFixed(1)}–{d.temperature_upper.toFixed(1)}</td>
                      <td>{d.rainfall.toFixed(1)} mm</td>
                      <td>{Math.round(d.confidence * 100)}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        <button className="dl-btn" onClick={downloadPDF}>
          ⬇ Export PDF Report
        </button>
      </div>
    </div>
  )
}
