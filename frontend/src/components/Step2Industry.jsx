import React from 'react'
import './Step.css'

const Step2Industry = ({ formData, industryData, onComplete, setLoading, setError, onBack }) => {
  const handleContinue = () => {
    if (!industryData) {
      setError('Industry data is missing')
      return
    }
    onComplete({ nextStep: 3 })
  }

  if (!industryData) {
    return (
      <div className="step-container">
        <p>No industry data available. Please go back and complete Step 1.</p>
        <button onClick={onBack} className="btn-secondary">Go Back</button>
      </div>
    )
  }

  const getConfidenceColor = (confidence) => {
    if (confidence >= 0.9) return '#4caf50'
    if (confidence >= 0.7) return '#ff9800'
    if (confidence >= 0.5) return '#ff9800'
    return '#f44336'
  }

  const getConfidenceText = (confidence) => {
    if (confidence >= 0.9) return 'Very High'
    if (confidence >= 0.7) return 'High'
    if (confidence >= 0.5) return 'Moderate'
    return 'Low'
  }

  return (
    <div className="step-container">
      <h3>Step 2: Industry Detection Results</h3>
      
      <div className="industry-results">
        <div className="result-card">
          <div className="result-label">Industry</div>
          <div className="result-value">{industryData.industry}</div>
        </div>

        {industryData.industry_code && (
          <div className="result-card">
            <div className="result-label">Industry Code (NAICS)</div>
            <div className="result-value">{industryData.industry_code}</div>
          </div>
        )}

        <div className="result-card">
          <div className="result-label">Confidence</div>
          <div className="result-value" style={{ color: getConfidenceColor(industryData.confidence) }}>
            {getConfidenceText(industryData.confidence)} ({industryData.confidence.toFixed(2)})
          </div>
        </div>

        {industryData.keywords && industryData.keywords.length > 0 && (
          <div className="result-card">
            <div className="result-label">Keywords</div>
            <div className="result-value">
              <div className="tags">
                {industryData.keywords.map((keyword, idx) => (
                  <span key={idx} className="tag">{keyword}</span>
                ))}
              </div>
            </div>
          </div>
        )}

        {industryData.assumptions && industryData.assumptions.length > 0 && (
          <div className="result-card">
            <div className="result-label">Assumptions</div>
            <div className="result-value">
              <ul>
                {industryData.assumptions.map((assumption, idx) => (
                  <li key={idx}>{assumption}</li>
                ))}
              </ul>
            </div>
          </div>
        )}
      </div>

      <div className="step-actions">
        <button onClick={onBack} className="btn-secondary">Back</button>
        <button onClick={handleContinue} className="btn-primary">
          Continue to SBP Generation
        </button>
      </div>
    </div>
  )
}

export default Step2Industry

