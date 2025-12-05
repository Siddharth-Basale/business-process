import React, { useState, useEffect, useRef } from 'react'
import './Step.css'
import { generateSBPs } from '../services/api'

const Step3SBPs = ({
  formData,
  industryData,
  sbps,
  selectedSbpIds,
  onComplete,
  setLoading,
  setError,
  onBack,
  setSelectedSbpIds,
  loading = false,
}) => {
  const [localSelected, setLocalSelected] = useState(selectedSbpIds)
  const hasLoadedRef = useRef(false)
  const isLoadingRef = useRef(false)

  // Sync local selected with props
  useEffect(() => {
    setLocalSelected(selectedSbpIds)
  }, [selectedSbpIds])

  // Load SBPs only once when component mounts and sbps are empty
  useEffect(() => {
    if (sbps.length === 0 && !hasLoadedRef.current && !isLoadingRef.current) {
      hasLoadedRef.current = true
      isLoadingRef.current = true
      loadSBPs()
    }
  }, [sbps.length])

  const loadSBPs = async (force = false) => {
    // If already loading and not forced, prevent duplicate calls
    if (isLoadingRef.current && !force) return
    
    // Reset refs if forced (manual button click)
    if (force) {
      hasLoadedRef.current = false
      isLoadingRef.current = false
    }
    
    isLoadingRef.current = true
    setLoading(true)
    setError(null)

    try {
      const industryJson = industryData ? {
        industry: industryData.industry,
        industry_code: industryData.industry_code,
        confidence: industryData.confidence,
        keywords: industryData.keywords,
        assumptions: industryData.assumptions,
      } : null

      const response = await generateSBPs(
        formData.highLevelPrompt,
        formData.erpVendor,
        formData.maxSBPs,
        industryJson
      )
      
      onComplete({ sbps: response.sbps })
      hasLoadedRef.current = true
    } catch (err) {
      setError(err.response?.data?.detail || err.message || 'Failed to generate SBPs')
      hasLoadedRef.current = false // Allow retry on error
    } finally {
      setLoading(false)
      isLoadingRef.current = false
    }
  }

  const handleGenerateClick = () => {
    loadSBPs(true) // Force reload when button is clicked
  }

  const toggleSelection = (sbpId) => {
    setLocalSelected((prev) =>
      prev.includes(sbpId)
        ? prev.filter((id) => id !== sbpId)
        : [...prev, sbpId]
    )
  }

  const selectAll = () => {
    setLocalSelected(sbps.map((s) => s.id))
  }

  const deselectAll = () => {
    setLocalSelected([])
  }

  const handleContinue = () => {
    if (localSelected.length === 0) {
      setError('Please select at least one SBP')
      return
    }
    setSelectedSbpIds(localSelected)
    onComplete({ selectedSbpIds: localSelected, nextStep: 4 })
  }

  const getPriorityColor = (priority) => {
    switch (priority) {
      case 'High': return '#f44336'
      case 'Medium': return '#ff9800'
      case 'Low': return '#4caf50'
      default: return '#666'
    }
  }

  const getComplexityColor = (complexity) => {
    switch (complexity) {
      case 'High': return '#f44336'
      case 'Medium': return '#ff9800'
      case 'Low': return '#4caf50'
      default: return '#666'
    }
  }

  return (
    <div className="step-container">
      <h3>Step 3: Select Standard Business Processes (SBPs)</h3>

      {sbps.length === 0 ? (
        <div className="empty-state">
          <p>No SBPs available. Click the button below to generate them.</p>
          <button onClick={handleGenerateClick} className="btn-primary" disabled={loading}>
            {loading ? 'Generating...' : 'Generate SBPs'}
          </button>
        </div>
      ) : (
        <>
          <div className="selection-controls">
            <button onClick={selectAll} className="btn-small">Select All</button>
            <button onClick={deselectAll} className="btn-small">Deselect All</button>
            <span className="selection-count">
              {localSelected.length} of {sbps.length} selected
            </span>
          </div>

          <div className="sbp-grid">
            {sbps.map((sbp) => (
              <div
                key={sbp.id}
                className={`sbp-card ${localSelected.includes(sbp.id) ? 'selected' : ''}`}
                onClick={() => toggleSelection(sbp.id)}
              >
                <div className="sbp-header">
                  <input
                    type="checkbox"
                    checked={localSelected.includes(sbp.id)}
                    onChange={() => toggleSelection(sbp.id)}
                    onClick={(e) => e.stopPropagation()}
                  />
                  <h4>{sbp.title}</h4>
                </div>
                <p className="sbp-description">{sbp.description}</p>
                <div className="sbp-meta">
                  <div className="sbp-tags">
                    {sbp.erp_modules.map((module, idx) => (
                      <span key={idx} className="module-tag">{module}</span>
                    ))}
                  </div>
                  <div className="sbp-badges">
                    <span
                      className="badge"
                      style={{ backgroundColor: getPriorityColor(sbp.priority) }}
                    >
                      {sbp.priority}
                    </span>
                    <span
                      className="badge"
                      style={{ backgroundColor: getComplexityColor(sbp.complexity) }}
                    >
                      {sbp.complexity}
                    </span>
                    <span className="badge effort">{sbp.estimated_effort_days} days</span>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </>
      )}

      <div className="step-actions">
        <button onClick={onBack} className="btn-secondary">Back</button>
        <button onClick={handleContinue} className="btn-primary" disabled={localSelected.length === 0}>
          Continue to Questions
        </button>
      </div>
    </div>
  )
}

export default Step3SBPs

