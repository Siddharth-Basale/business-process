import axios from 'axios'

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
})

export const detectIndustry = async (highLevelPrompt) => {
  const response = await api.post('/api/detect-industry', {
    high_level_prompt: highLevelPrompt,
  })
  return response.data
}

export const generateSBPs = async (highLevelPrompt, erpVendor, maxSBPs, industryJson = null) => {
  const response = await api.post('/api/generate-sbps', {
    high_level_prompt: highLevelPrompt,
    erp_vendor: erpVendor,
    max_sbps: maxSBPs,
    industry_json: industryJson,
  })
  return response.data
}

export const generateQuestions = async (highLevelPrompt, selectedSbpIds, allSBPs, industryJson = null) => {
  const response = await api.post('/api/generate-questions', {
    high_level_prompt: highLevelPrompt,
    selected_sbp_ids: selectedSbpIds,
    all_sbps: allSBPs,
    industry_json: industryJson,
  })
  return response.data
}

export const generateTestCases = async (
  highLevelPrompt,
  selectedSBPs,
  answersToQuestions = {},
  industryJson = null,
  erpVendor = 'SAP'
) => {
  const response = await api.post('/api/generate-testcases', {
    high_level_prompt: highLevelPrompt,
    selected_sbps: selectedSBPs,
    answers_to_questions: answersToQuestions,
    industry_json: industryJson,
    erp_vendor: erpVendor,
  })
  return response.data
}

export const fullWorkflow = async (
  highLevelPrompt,
  erpVendor = 'SAP',
  maxSBPs = 6,
  selectedSbpIds = null,
  answersToQuestions = {}
) => {
  const response = await api.post('/api/full-workflow', {
    high_level_prompt: highLevelPrompt,
    erp_vendor: erpVendor,
    max_sbps: maxSBPs,
    selected_sbp_ids: selectedSbpIds,
    answers_to_questions: answersToQuestions,
  })
  return response.data
}

export const generatePlantUML = async (testCases, diagramType = 'sequence') => {
  const response = await api.post('/api/generate-plantuml', {
    testcases: testCases,
    diagram_type: diagramType,
  })
  return response.data
}

export const renderPlantUML = async (plantumlCode) => {
  const response = await api.post(
    '/api/render-plantuml',
    { plantuml_code: plantumlCode },
    { responseType: 'blob' }
  )
  return response.data
}

export const generateAndRenderPlantUML = async (testCases, diagramType = 'sequence') => {
  const response = await api.post(
    '/api/generate-and-render-plantuml',
    {
      testcases: testCases,
      diagram_type: diagramType,
    },
    { responseType: 'blob' }
  )
  return response.data
}

export const editPlantUML = async (plantumlCode, editPrompt, diagramType = 'sequence') => {
  const response = await api.post('/api/edit-plantuml', {
    plantuml_code: plantumlCode,
    edit_prompt: editPrompt,
    diagram_type: diagramType,
  })
  return response.data
}

export const editAndRenderPlantUML = async (plantumlCode, editPrompt, diagramType = 'sequence') => {
  const response = await api.post(
    '/api/edit-and-render-plantuml',
    {
      plantuml_code: plantumlCode,
      edit_prompt: editPrompt,
      diagram_type: diagramType,
    },
    { responseType: 'blob' }
  )
  return response.data
}

export default api

