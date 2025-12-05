import React, { useState } from 'react'
import './App.css'
import WorkflowWizard from './components/WorkflowWizard'

function App() {
  return (
    <div className="App">
      <header className="App-header">
        <h1>ERP Agent</h1>
        <p>Business Process Generator</p>
      </header>
      <main>
        <WorkflowWizard />
      </main>
    </div>
  )
}

export default App

