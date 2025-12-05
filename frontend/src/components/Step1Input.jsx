import React from 'react'
import './Step.css'
import { detectIndustry } from '../services/api'

const Step1Input = ({ formData, updateFormData, onComplete, setLoading, setError }) => {
  const handleSubmit = async (e) => {
    e.preventDefault()
    
    if (!formData.highLevelPrompt.trim()) {
      setError('Please enter a business prompt')
      return
    }

    setLoading(true)
    setError(null)

    try {
      const industryData = await detectIndustry(formData.highLevelPrompt)
      onComplete({
        industry: industryData,
        nextStep: 2,
      })
    } catch (err) {
      setError(err.response?.data?.detail || err.message || 'Failed to detect industry')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="step-container">
      <h3>Step 1: Enter Business Information</h3>
      <form onSubmit={handleSubmit} className="step-form">
        <div className="form-group">
          <label htmlFor="prompt">
            High-Level Business Prompt <span className="required">*</span>
          </label>
          <textarea
            id="prompt"
            value={formData.highLevelPrompt}
            onChange={(e) => updateFormData('highLevelPrompt', e.target.value)}
            placeholder="Describe your business, industry, and what ERP processes you need..."
            rows={6}
            required
          />
          <small>Example: "I own a franchise of sporting goods stores with 200+ locations. We distribute sports equipment and trophies."</small>
        </div>

        <div className="form-row">
          <div className="form-group">
            <label htmlFor="erpVendor">ERP Vendor</label>
            <select
              id="erpVendor"
              value={formData.erpVendor}
              onChange={(e) => updateFormData('erpVendor', e.target.value)}
            >
              <option value="SAP">SAP</option>
              <option value="Oracle">Oracle</option>
              <option value="Microsoft D365">Microsoft D365</option>
              <option value="Other">Other</option>
            </select>
          </div>

          <div className="form-group">
            <label htmlFor="maxSBPs">Max SBPs to Generate</label>
            <input
              type="number"
              id="maxSBPs"
              value={formData.maxSBPs}
              onChange={(e) => updateFormData('maxSBPs', parseInt(e.target.value) || 6)}
              min="1"
              max="20"
            />
          </div>
        </div>

        <button type="submit" className="btn-primary">
          Detect Industry & Continue
        </button>
      </form>
    </div>
  )
}

export default Step1Input

