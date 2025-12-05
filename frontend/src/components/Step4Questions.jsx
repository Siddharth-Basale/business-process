import React, { useState, useEffect, useRef } from 'react'
import './Step.css'
import { generateQuestions } from '../services/api'

const Step4Questions = ({
  formData,
  industryData,
  selectedSbpIds,
  sbps,
  questions,
  answers,
  onComplete,
  setLoading,
  setError,
  onBack,
  setAnswers,
  loading = false,
}) => {
  const [localAnswers, setLocalAnswers] = useState(answers)
  const [localQuestions, setLocalQuestions] = useState(questions)
  const hasLoadedRef = useRef(false)
  const isLoadingRef = useRef(false)

  // Sync local state with props
  useEffect(() => {
    setLocalAnswers(answers)
  }, [answers])

  useEffect(() => {
    setLocalQuestions(questions)
  }, [questions])

  // Load questions only once when component mounts
  useEffect(() => {
    if (localQuestions.length === 0 && selectedSbpIds.length > 0 && !hasLoadedRef.current && !isLoadingRef.current) {
      hasLoadedRef.current = true
      isLoadingRef.current = true
      loadQuestions()
    }
  }, [localQuestions.length, selectedSbpIds.length])

  const loadQuestions = async (force = false) => {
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

      const allSBPsData = sbps.map((s) => ({
        id: s.id,
        title: s.title,
        description: s.description,
        erp_modules: s.erp_modules,
        priority: s.priority,
        complexity: s.complexity,
      }))

      const response = await generateQuestions(
        formData.highLevelPrompt,
        selectedSbpIds,
        allSBPsData,
        industryJson
      )

      setLocalQuestions(response.questions)
      onComplete({ questions: response.questions })
      hasLoadedRef.current = true
    } catch (err) {
      setError(err.response?.data?.detail || err.message || 'Failed to generate questions')
      hasLoadedRef.current = false // Allow retry on error
    } finally {
      setLoading(false)
      isLoadingRef.current = false
    }
  }

  const handleGenerateClick = () => {
    loadQuestions(true) // Force reload when button is clicked
  }

  const updateAnswer = (questionId, value) => {
    setLocalAnswers((prev) => ({ ...prev, [questionId]: value }))
  }

  const handleContinue = () => {
    setAnswers(localAnswers)
    onComplete({ answers: localAnswers, nextStep: 5 })
  }

  const handleSkip = () => {
    onComplete({ answers: {}, nextStep: 5 })
  }

  return (
    <div className="step-container">
      <h3>Step 4: Clarifying Questions (Optional)</h3>

      {localQuestions.length === 0 ? (
        <div className="empty-state">
          <p>No questions available. Click the button below to generate them.</p>
          <button onClick={handleGenerateClick} className="btn-primary" disabled={loading}>
            {loading ? 'Generating...' : 'Generate Questions'}
          </button>
        </div>
      ) : (
        <>
          <p className="step-description">
            Please answer the following questions to improve the quality of test cases.
            You can skip this step if you prefer.
          </p>

          <div className="questions-list">
            {localQuestions.map((question) => (
              <div key={question.id} className="question-card">
                <div className="question-header">
                  <span className="question-id">{question.id}</span>
                  {question.required && <span className="required-badge">Required</span>}
                </div>
                <p className="question-text">{question.question}</p>
                {question.rationale && (
                  <p className="question-rationale">{question.rationale}</p>
                )}
                <textarea
                  value={localAnswers[question.id] || ''}
                  onChange={(e) => updateAnswer(question.id, e.target.value)}
                  placeholder="Enter your answer..."
                  rows={3}
                  className="answer-input"
                />
              </div>
            ))}
          </div>
        </>
      )}

      <div className="step-actions">
        <button onClick={onBack} className="btn-secondary">Back</button>
        <button onClick={handleSkip} className="btn-secondary">Skip Questions</button>
        <button onClick={handleContinue} className="btn-primary">
          Continue to Test Cases
        </button>
      </div>
    </div>
  )
}

export default Step4Questions

