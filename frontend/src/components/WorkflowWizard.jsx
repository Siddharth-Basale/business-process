import React, { useState } from 'react'
import './WorkflowWizard.css'
import Step1Input from './Step1Input'
import Step2Industry from './Step2Industry'
import Step3SBPs from './Step3SBPs'
import Step4Questions from './Step4Questions'
import Step5TestCases from './Step5TestCases'

const WorkflowWizard = () => {
  const [currentStep, setCurrentStep] = useState(1)
  const [formData, setFormData] = useState({
    highLevelPrompt: '',
    erpVendor: 'SAP',
    maxSBPs: 6,
  })
  const [industryData, setIndustryData] = useState(null)
  const [sbps, setSBPs] = useState([])
  const [selectedSbpIds, setSelectedSbpIds] = useState([])
  const [questions, setQuestions] = useState([])
  const [answers, setAnswers] = useState({})
  const [testCases, setTestCases] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  const updateFormData = (field, value) => {
    setFormData((prev) => ({ ...prev, [field]: value }))
  }

  const handleStepComplete = (stepData) => {
    if (stepData.industry) setIndustryData(stepData.industry)
    if (stepData.sbps) setSBPs(stepData.sbps)
    if (stepData.selectedSbpIds) setSelectedSbpIds(stepData.selectedSbpIds)
    if (stepData.questions) setQuestions(stepData.questions)
    if (stepData.answers) setAnswers((prev) => ({ ...prev, ...stepData.answers }))
    if (stepData.testCases) setTestCases(stepData.testCases)
    
    if (stepData.nextStep) {
      setCurrentStep(stepData.nextStep)
    }
  }

  const resetWorkflow = () => {
    setCurrentStep(1)
    setFormData({
      highLevelPrompt: '',
      erpVendor: 'SAP',
      maxSBPs: 6,
    })
    setIndustryData(null)
    setSBPs([])
    setSelectedSbpIds([])
    setQuestions([])
    setAnswers({})
    setTestCases([])
    setError(null)
  }

  return (
    <div className="workflow-wizard">
      <div className="wizard-header">
        <h2>ERP Business Process Generator</h2>
        <div className="step-indicator">
          {[1, 2, 3, 4, 5].map((step) => (
            <div
              key={step}
              className={`step-dot ${currentStep >= step ? 'active' : ''} ${currentStep === step ? 'current' : ''}`}
            >
              {step}
            </div>
          ))}
        </div>
      </div>

      {error && (
        <div className="error-message">
          <strong>Error:</strong> {error}
          <button onClick={() => setError(null)}>Dismiss</button>
        </div>
      )}

      <div className="wizard-content">
        {currentStep === 1 && (
          <Step1Input
            formData={formData}
            updateFormData={updateFormData}
            onComplete={handleStepComplete}
            setLoading={setLoading}
            setError={setError}
          />
        )}

        {currentStep === 2 && (
          <Step2Industry
            formData={formData}
            industryData={industryData}
            onComplete={handleStepComplete}
            setLoading={setLoading}
            setError={setError}
            onBack={() => setCurrentStep(1)}
          />
        )}

        {currentStep === 3 && (
          <Step3SBPs
            formData={formData}
            industryData={industryData}
            sbps={sbps}
            selectedSbpIds={selectedSbpIds}
            onComplete={handleStepComplete}
            setLoading={setLoading}
            setError={setError}
            onBack={() => setCurrentStep(2)}
            setSelectedSbpIds={setSelectedSbpIds}
            loading={loading}
          />
        )}

        {currentStep === 4 && (
          <Step4Questions
            formData={formData}
            industryData={industryData}
            selectedSbpIds={selectedSbpIds}
            sbps={sbps}
            questions={questions}
            answers={answers}
            onComplete={handleStepComplete}
            setLoading={setLoading}
            setError={setError}
            onBack={() => setCurrentStep(3)}
            setAnswers={setAnswers}
            loading={loading}
          />
        )}

        {currentStep === 5 && (
          <Step5TestCases
            formData={formData}
            industryData={industryData}
            selectedSbpIds={selectedSbpIds}
            sbps={sbps}
            answers={answers}
            testCases={testCases}
            onComplete={handleStepComplete}
            setLoading={setLoading}
            setError={setError}
            onBack={() => setCurrentStep(4)}
            onReset={resetWorkflow}
            loading={loading}
          />
        )}
      </div>

      {loading && (
        <div className="loading-overlay">
          <div className="spinner"></div>
          <p>Processing...</p>
        </div>
      )}
    </div>
  )
}

export default WorkflowWizard

