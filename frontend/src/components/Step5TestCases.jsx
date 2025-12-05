import React, { useState, useEffect, useRef } from 'react'
import './Step.css'
import { generateTestCases, generateAndRenderPlantUML, editAndRenderPlantUML, generatePlantUML, editPlantUML } from '../services/api'
import { testCasesToCSV, downloadCSV } from '../utils/csvExport'

const Step5TestCases = ({
  formData,
  industryData,
  selectedSbpIds,
  sbps,
  answers,
  testCases,
  onComplete,
  setLoading,
  setError,
  onBack,
  onReset,
  loading = false,
}) => {
  const [localTestCases, setLocalTestCases] = useState(testCases)
  const [plantumlImage, setPlantumlImage] = useState(null)
  const [plantumlCode, setPlantumlCode] = useState(null)
  const [diagramType, setDiagramType] = useState('sequence')
  const [showEditModal, setShowEditModal] = useState(false)
  const [editPrompt, setEditPrompt] = useState('')
  const hasLoadedRef = useRef(false)
  const isLoadingRef = useRef(false)

  // Sync local test cases with props
  useEffect(() => {
    setLocalTestCases(testCases)
  }, [testCases])

  // Load test cases only once when component mounts
  useEffect(() => {
    if (localTestCases.length === 0 && selectedSbpIds.length > 0 && !hasLoadedRef.current && !isLoadingRef.current) {
      hasLoadedRef.current = true
      isLoadingRef.current = true
      loadTestCases()
    }
  }, [localTestCases.length, selectedSbpIds.length])

  const loadTestCases = async (force = false) => {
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

      const selectedSBPsData = sbps.filter((s) => selectedSbpIds.includes(s.id))

      const response = await generateTestCases(
        formData.highLevelPrompt,
        selectedSBPsData,
        answers,
        industryJson,
        formData.erpVendor
      )

      setLocalTestCases(response.testcases)
      onComplete({ testCases: response.testcases })
      hasLoadedRef.current = true
    } catch (err) {
      setError(err.response?.data?.detail || err.message || 'Failed to generate test cases')
      hasLoadedRef.current = false // Allow retry on error
    } finally {
      setLoading(false)
      isLoadingRef.current = false
    }
  }

  const handleGenerateClick = () => {
    loadTestCases(true) // Force reload when button is clicked
  }

  const getPriorityColor = (priority) => {
    switch (priority) {
      case 'High': return '#f44336'
      case 'Medium': return '#ff9800'
      case 'Low': return '#4caf50'
      default: return '#666'
    }
  }

  const getTestTypeColor = (testType) => {
    switch (testType) {
      case 'E2E': return '#2196f3'
      case 'Integration': return '#9c27b0'
      case 'Functional': return '#00bcd4'
      case 'Regression': return '#ff5722'
      default: return '#666'
    }
  }

  const handleDownloadCSV = () => {
    if (localTestCases.length === 0) {
      setError('No test cases to download')
      return
    }

    try {
      const csvContent = testCasesToCSV(localTestCases)
      const timestamp = new Date().toISOString().split('T')[0]
      const filename = `test_cases_${timestamp}.csv`
      downloadCSV(csvContent, filename)
    } catch (err) {
      setError('Failed to generate CSV file: ' + err.message)
    }
  }

  const handleGeneratePlantUML = async () => {
    if (localTestCases.length === 0) {
      setError('No test cases available to generate diagram')
      return
    }

    setLoading(true)
    setError(null)
    setPlantumlImage(null)
    setPlantumlCode(null)

    try {
      // Convert test cases to the format expected by the API
      const testCasesData = localTestCases.map((tc) => ({
        id: tc.id,
        title: tc.title,
        steps: tc.steps || [],
        preconditions: tc.preconditions || [],
        expected_results: tc.expected_results || [],
        related_sbp_ids: tc.related_sbp_ids || [],
      }))

      // First generate PlantUML code to store it
      const codeResponse = await generatePlantUML(testCasesData, diagramType)
      setPlantumlCode(codeResponse.plantuml_code)

      // Then generate and render PlantUML
      const blob = await generateAndRenderPlantUML(testCasesData, diagramType)
      
      // Create object URL from blob
      const imageUrl = URL.createObjectURL(blob)
      setPlantumlImage(imageUrl)
    } catch (err) {
      setError(err.response?.data?.detail || err.message || 'Failed to generate PlantUML diagram')
    } finally {
      setLoading(false)
    }
  }

  const handleEditDiagram = async () => {
    if (!plantumlCode) {
      setError('No PlantUML code available to edit')
      return
    }

    if (!editPrompt.trim()) {
      setError('Please enter edit instructions')
      return
    }

    setLoading(true)
    setError(null)

    try {
      // First edit PlantUML code to get the new code
      const codeResponse = await editPlantUML(plantumlCode, editPrompt, diagramType)
      const newPlantumlCode = codeResponse.plantuml_code
      setPlantumlCode(newPlantumlCode) // Update stored code

      // Then render the edited PlantUML
      const blob = await editAndRenderPlantUML(plantumlCode, editPrompt, diagramType)
      
      // Update the image
      if (plantumlImage) {
        URL.revokeObjectURL(plantumlImage) // Clean up old image URL
      }
      
      const imageUrl = URL.createObjectURL(blob)
      setPlantumlImage(imageUrl)
      
      // Close modal and reset edit prompt
      setShowEditModal(false)
      setEditPrompt('')
    } catch (err) {
      setError(err.response?.data?.detail || err.message || 'Failed to edit PlantUML diagram')
    } finally {
      setLoading(false)
    }
  }

  const handleOpenEditModal = () => {
    if (!plantumlCode) {
      setError('No diagram available to edit. Please generate a diagram first.')
      return
    }
    setShowEditModal(true)
    setEditPrompt('')
  }

  const handleCloseEditModal = () => {
    setShowEditModal(false)
    setEditPrompt('')
  }

  return (
    <div className="step-container">
      <h3>Step 5: Generated Test Cases</h3>

      {localTestCases.length === 0 ? (
        <div className="empty-state">
          <p>No test cases available. Click the button below to generate them.</p>
          <button onClick={handleGenerateClick} className="btn-primary" disabled={loading}>
            {loading ? 'Generating...' : 'Generate Test Cases'}
          </button>
        </div>
      ) : (
        <>
          <div className="testcases-summary">
            <div className="summary-content">
              <p>
                <strong>{localTestCases.length}</strong> test case(s) generated for{' '}
                <strong>{selectedSbpIds.length}</strong> selected SBP(s)
              </p>
            </div>
            <div className="summary-actions">
              <div className="diagram-type-selector">
                <label htmlFor="diagramType">Diagram Type:</label>
                <select
                  id="diagramType"
                  value={diagramType}
                  onChange={(e) => setDiagramType(e.target.value)}
                  className="diagram-select"
                >
                  <option value="sequence">Sequence Diagram</option>
                  <option value="activity">Activity Diagram</option>
                  <option value="flowchart">Flowchart</option>
                </select>
              </div>
              <button onClick={handleGeneratePlantUML} className="btn-plantuml">
                📊 Generate PlantUML Diagram
              </button>
              <button onClick={handleDownloadCSV} className="btn-download">
                📥 Download CSV
              </button>
            </div>
          </div>

          {plantumlImage && (
            <div className="plantuml-diagram-container">
              <h4>Generated PlantUML Diagram</h4>
              <div className="diagram-image-wrapper">
                <img
                  src={plantumlImage}
                  alt="PlantUML Diagram"
                  className="plantuml-image"
                />
                <div className="diagram-actions">
                  <a
                    href={plantumlImage}
                    download="plantuml_diagram.png"
                    className="btn-download-image"
                  >
                    💾 Download Image
                  </a>
                  <button
                    onClick={handleOpenEditModal}
                    className="btn-edit-image"
                  >
                    ✏️ Edit Diagram
                  </button>
                </div>
              </div>
            </div>
          )}

          {/* Edit Modal */}
          {showEditModal && (
            <div className="modal-overlay" onClick={handleCloseEditModal}>
              <div className="modal-content" onClick={(e) => e.stopPropagation()}>
                <div className="modal-header">
                  <h3>Edit PlantUML Diagram</h3>
                  <button className="modal-close" onClick={handleCloseEditModal}>×</button>
                </div>
                <div className="modal-body">
                  <p className="modal-description">
                    Describe the changes you want to make to the diagram:
                  </p>
                  <textarea
                    value={editPrompt}
                    onChange={(e) => setEditPrompt(e.target.value)}
                    placeholder="e.g., Add a new step after step 3, Change the color of the error handling flow, Add a decision point for validation..."
                    rows={6}
                    className="edit-prompt-input"
                  />
                </div>
                <div className="modal-footer">
                  <button onClick={handleCloseEditModal} className="btn-secondary">
                    Cancel
                  </button>
                  <button
                    onClick={handleEditDiagram}
                    className="btn-primary"
                    disabled={loading || !editPrompt.trim()}
                  >
                    {loading ? 'Editing...' : 'Apply Edit'}
                  </button>
                </div>
              </div>
            </div>
          )}

          <div className="testcases-list">
            {localTestCases.map((testCase) => (
              <div key={testCase.id} className="testcase-card">
                <div className="testcase-header">
                  <h4>{testCase.title}</h4>
                  <div className="testcase-badges">
                    <span
                      className="badge"
                      style={{ backgroundColor: getPriorityColor(testCase.priority) }}
                    >
                      {testCase.priority}
                    </span>
                    <span
                      className="badge"
                      style={{ backgroundColor: getTestTypeColor(testCase.test_type) }}
                    >
                      {testCase.test_type}
                    </span>
                    <span className="badge time">
                      {testCase.estimated_time_minutes} min
                    </span>
                  </div>
                </div>

                <div className="testcase-body">
                  <div className="testcase-section">
                    <strong>Related SBPs:</strong>
                    <div className="tags">
                      {testCase.related_sbp_ids.map((id, idx) => (
                        <span key={idx} className="tag">{id}</span>
                      ))}
                    </div>
                  </div>

                  {testCase.preconditions && testCase.preconditions.length > 0 && (
                    <div className="testcase-section">
                      <strong>Preconditions:</strong>
                      <ul>
                        {testCase.preconditions.map((precondition, idx) => (
                          <li key={idx}>{precondition}</li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {testCase.steps && testCase.steps.length > 0 && (
                    <div className="testcase-section">
                      <strong>Test Steps:</strong>
                      <ol>
                        {testCase.steps.map((step, idx) => (
                          <li key={idx}>{step}</li>
                        ))}
                      </ol>
                    </div>
                  )}

                  {testCase.expected_results && testCase.expected_results.length > 0 && (
                    <div className="testcase-section">
                      <strong>Expected Results:</strong>
                      <ul>
                        {testCase.expected_results.map((result, idx) => (
                          <li key={idx}>{result}</li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {testCase.acceptance_criteria && (
                    <div className="testcase-section">
                      <strong>Acceptance Criteria:</strong>
                      <p>{testCase.acceptance_criteria}</p>
                    </div>
                  )}

                  {testCase.test_data_examples && testCase.test_data_examples.length > 0 && (
                    <div className="testcase-section">
                      <strong>Test Data Examples:</strong>
                      <pre className="test-data">
                        {JSON.stringify(testCase.test_data_examples, null, 2)}
                      </pre>
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
        </>
      )}

      <div className="step-actions">
        <button onClick={onBack} className="btn-secondary">Back</button>
        <button onClick={onReset} className="btn-primary">
          Start New Workflow
        </button>
      </div>
    </div>
  )
}

export default Step5TestCases

