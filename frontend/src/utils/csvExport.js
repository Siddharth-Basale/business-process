/**
 * Utility function to convert test cases to CSV format
 */

/**
 * Escape CSV field value (handles commas, quotes, newlines)
 */
const escapeCSVField = (value) => {
  if (value === null || value === undefined) {
    return ''
  }
  
  const stringValue = String(value)
  
  // If the value contains comma, quote, or newline, wrap it in quotes and escape quotes
  if (stringValue.includes(',') || stringValue.includes('"') || stringValue.includes('\n')) {
    return `"${stringValue.replace(/"/g, '""')}"`
  }
  
  return stringValue
}

/**
 * Convert array to string representation for CSV
 */
const arrayToString = (arr) => {
  if (!Array.isArray(arr)) return ''
  return arr.join('; ')
}

/**
 * Convert test cases to CSV format
 */
export const testCasesToCSV = (testCases) => {
  if (!testCases || testCases.length === 0) {
    return ''
  }

  // Define CSV headers
  const headers = [
    'Test Case ID',
    'Title',
    'Priority',
    'Test Type',
    'Related SBP IDs',
    'Preconditions',
    'Test Steps',
    'Expected Results',
    'Acceptance Criteria',
    'Test Data Examples',
    'Estimated Time (minutes)'
  ]

  // Create CSV rows
  const rows = testCases.map((testCase) => {
    return [
      escapeCSVField(testCase.id || ''),
      escapeCSVField(testCase.title || ''),
      escapeCSVField(testCase.priority || ''),
      escapeCSVField(testCase.test_type || ''),
      escapeCSVField(arrayToString(testCase.related_sbp_ids || [])),
      escapeCSVField(arrayToString(testCase.preconditions || [])),
      escapeCSVField(arrayToString(testCase.steps || [])),
      escapeCSVField(arrayToString(testCase.expected_results || [])),
      escapeCSVField(testCase.acceptance_criteria || ''),
      escapeCSVField(
        testCase.test_data_examples && testCase.test_data_examples.length > 0
          ? JSON.stringify(testCase.test_data_examples)
          : ''
      ),
      escapeCSVField(testCase.estimated_time_minutes || 0)
    ]
  })

  // Combine headers and rows
  const csvContent = [
    headers.join(','),
    ...rows.map(row => row.join(','))
  ].join('\n')

  return csvContent
}

/**
 * Download CSV file
 */
export const downloadCSV = (csvContent, filename = 'test_cases.csv') => {
  // Create blob with CSV content
  const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' })
  
  // Create download link
  const link = document.createElement('a')
  const url = URL.createObjectURL(blob)
  
  link.setAttribute('href', url)
  link.setAttribute('download', filename)
  link.style.visibility = 'hidden'
  
  // Trigger download
  document.body.appendChild(link)
  link.click()
  
  // Cleanup
  document.body.removeChild(link)
  URL.revokeObjectURL(url)
}

