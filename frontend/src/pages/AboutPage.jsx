export default function AboutPage() {
  return (
    <div className="about-page">
      <div className="panel about-panel">
        <div className="about-hero">
          <span className="eyebrow">Climate Intelligence Platform</span>
          <h2>ClimateAI India</h2>
          <p className="about-subtitle">
            An AI-powered Climate Digital Twin for India — monitoring current conditions,
            predicting the future, and assessing climate risk across 400+ weather stations.
          </p>
        </div>

        <div className="about-grid">
          <div className="about-card">
            <div className="about-icon">🧠</div>
            <h4>LSTM AI Models</h4>
            <p>
              Deep learning models trained on 970,000+ records from India's weather stations.
              Separate models for temperature (R² 0.90) and rainfall forecasting.
            </p>
          </div>
          <div className="about-card">
            <div className="about-icon">🗺</div>
            <h4>Climate Digital Twin</h4>
            <p>
              Interactive map showing current and forecast climate conditions.
              Move through 14 days of AI-predicted future states of India's climate.
            </p>
          </div>
          <div className="about-card">
            <div className="about-icon">⚡</div>
            <h4>Real-Time Risk Engine</h4>
            <p>
              Composite risk scores computed from temperature, rainfall, wind, and pressure.
              Automated heatwave, heavy rain, and extreme weather alerts.
            </p>
          </div>
          <div className="about-card">
            <div className="about-icon">📊</div>
            <h4>Confidence Intervals</h4>
            <p>
              Every forecast comes with uncertainty bounds. The further into the future,
              the wider the interval — honest AI predictions.
            </p>
          </div>
        </div>

        <div className="about-tech">
          <h4>Technology Stack</h4>
          <div className="tech-tags">
            {['Python', 'FastAPI', 'TensorFlow LSTM', 'Pandas', 'React', 'Leaflet.js', 'Vite', 'SQLite'].map(t => (
              <span key={t} className="tech-tag">{t}</span>
            ))}
          </div>
        </div>

        <div className="about-data">
          <h4>Dataset</h4>
          <p>
            <strong>india_weather_rainfall_data.xlsx</strong> — 970,339 daily records,
            406 stations, 2015–2025. Features: temperature (avg/min/max), rainfall,
            wind speed, air pressure, elevation, coordinates.
          </p>
        </div>
      </div>
    </div>
  )
}
