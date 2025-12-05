#!/usr/bin/env python3
"""
FastAPI backend for ERP Agent workflow.

Exposes REST API endpoints for:
- Industry detection
- SBP generation
- Question generation
- Test case generation
"""

from fastapi import FastAPI, HTTPException, File, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional
import os
import sys
import json
import base64
import tempfile
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Import functions and classes from agentic.py
from agentic import (
    SimpleLangGraph,
    extract_industry_value,
    call_llm_with_schema,
    SYSTEM_BASE
)

# Import PlantUML service
from plantuml_service import render_plantuml_from_text

# Initialize FastAPI app
app = FastAPI(
    title="ERP Agent API",
    description="API for ERP Business Process Generation",
    version="1.0.0"
)

# Configure CORS for React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],  # React dev servers
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global flow instance (can be made per-request if needed)
flow = SimpleLangGraph()

# ---------------------------
# Pydantic Models
# ---------------------------

class IndustryDetectionRequest(BaseModel):
    high_level_prompt: str = Field(..., description="High-level business prompt")

class IndustryDetectionResponse(BaseModel):
    industry: str
    industry_code: Optional[str] = None
    confidence: float = Field(..., ge=0.0, le=1.0)
    keywords: List[str]
    assumptions: List[str]

class SBPGenerationRequest(BaseModel):
    high_level_prompt: str
    erp_vendor: str = Field(default="SAP", description="ERP vendor name")
    max_sbps: int = Field(default=6, ge=1, le=20, description="Maximum number of SBPs to generate")
    industry_json: Optional[Dict[str, Any]] = None  # Optional: can provide pre-detected industry

class SBPItem(BaseModel):
    id: str
    title: str
    description: str
    erp_modules: List[str]
    priority: str
    complexity: str
    estimated_effort_days: int
    input_artifacts: List[str] = []
    output_artifacts: List[str] = []
    assumptions: List[str] = []

class SBPGenerationResponse(BaseModel):
    sbps: List[SBPItem]

class QuestionGenerationRequest(BaseModel):
    high_level_prompt: str
    selected_sbp_ids: List[str] = Field(..., description="List of selected SBP IDs")
    all_sbps: List[Dict[str, Any]] = Field(..., description="All available SBPs")
    industry_json: Optional[Dict[str, Any]] = None

class QuestionItem(BaseModel):
    id: str
    question: str
    rationale: str
    required: bool

class QuestionGenerationResponse(BaseModel):
    questions: List[QuestionItem]

class TestCaseGenerationRequest(BaseModel):
    high_level_prompt: str
    selected_sbps: List[Dict[str, Any]] = Field(..., description="Selected SBPs with full details")
    answers_to_questions: Dict[str, str] = Field(default_factory=dict, description="Answers to clarifying questions")
    industry_json: Optional[Dict[str, Any]] = None
    erp_vendor: str = Field(default="SAP")

class TestCaseItem(BaseModel):
    id: str
    title: str
    related_sbp_ids: List[str]
    priority: str
    test_type: str
    preconditions: List[str]
    steps: List[str]
    expected_results: List[str]
    test_data_examples: List[Dict[str, Any]] = []
    acceptance_criteria: str
    estimated_time_minutes: int

class TestCaseGenerationResponse(BaseModel):
    testcases: List[TestCaseItem]

class FullWorkflowRequest(BaseModel):
    high_level_prompt: str
    erp_vendor: str = Field(default="SAP")
    max_sbps: int = Field(default=6, ge=1, le=20)
    selected_sbp_ids: Optional[List[str]] = None  # If None, all SBPs are selected
    answers_to_questions: Dict[str, str] = Field(default_factory=dict)

class FullWorkflowResponse(BaseModel):
    industry: IndustryDetectionResponse
    sbps: List[SBPItem]
    questions: List[QuestionItem]
    testcases: List[TestCaseItem]

class PlantUMLGenerationRequest(BaseModel):
    testcases: List[Dict[str, Any]] = Field(..., description="List of test cases to convert to PlantUML")
    diagram_type: str = Field(default="sequence", description="Type of diagram: sequence, activity, or flowchart")

class PlantUMLGenerationResponse(BaseModel):
    plantuml_code: str
    message: str

class PlantUMLRenderRequest(BaseModel):
    plantuml_code: str = Field(..., description="PlantUML code to render")

class PlantUMLEditRequest(BaseModel):
    plantuml_code: str = Field(..., description="Original PlantUML code to edit")
    edit_prompt: str = Field(..., description="Description of desired changes to the diagram")
    diagram_type: str = Field(default="sequence", description="Type of diagram being edited")

# ---------------------------
# API Endpoints
# ---------------------------

@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "status": "ok",
        "message": "ERP Agent API is running",
        "version": "1.0.0"
    }

@app.post("/api/detect-industry", response_model=IndustryDetectionResponse)
async def detect_industry(request: IndustryDetectionRequest):
    """
    Step 1: Detect industry from high-level business prompt.
    """
    try:
        # Create a new flow instance for this request
        flow_instance = SimpleLangGraph()
        industry_json = flow_instance.run_industry(request.high_level_prompt)
        
        # Extract values using helper function
        industry = extract_industry_value(industry_json, "industry", "Unknown")
        industry_code = extract_industry_value(industry_json, "industry_code")
        confidence = extract_industry_value(industry_json, "confidence", 0.0)
        keywords = extract_industry_value(industry_json, "keywords", [])
        assumptions = extract_industry_value(industry_json, "assumptions", [])
        
        # Normalize values
        if not isinstance(industry, str):
            industry = "Unknown"
        if industry_code is None or isinstance(industry_code, dict):
            industry_code = None
        if not isinstance(confidence, (int, float)):
            confidence = 0.0
        if not isinstance(keywords, list):
            keywords = []
        if not isinstance(assumptions, list):
            assumptions = []
        
        return IndustryDetectionResponse(
            industry=str(industry),
            industry_code=str(industry_code) if industry_code else None,
            confidence=float(confidence),
            keywords=[str(k) for k in keywords],
            assumptions=[str(a) for a in assumptions]
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Industry detection failed: {str(e)}")

@app.post("/api/generate-sbps", response_model=SBPGenerationResponse)
async def generate_sbps(request: SBPGenerationRequest):
    """
    Step 2: Generate Standard Business Processes (SBPs).
    If industry_json is provided, uses it; otherwise detects industry first.
    """
    try:
        flow_instance = SimpleLangGraph()
        
        # If industry_json is provided, use it; otherwise detect
        if request.industry_json:
            flow_instance.outputs.industry_json = request.industry_json
        else:
            flow_instance.run_industry(request.high_level_prompt)
        
        sbps = flow_instance.run_sbps(
            request.high_level_prompt,
            request.erp_vendor,
            request.max_sbps
        )
        
        # Convert to response model
        sbp_items = []
        for sbp in sbps:
            sbp_items.append(SBPItem(
                id=sbp.get("id", ""),
                title=sbp.get("title", ""),
                description=sbp.get("description", ""),
                erp_modules=sbp.get("erp_modules", []),
                priority=sbp.get("priority", "Medium"),
                complexity=sbp.get("complexity", "Medium"),
                estimated_effort_days=sbp.get("estimated_effort_days", 0),
                input_artifacts=sbp.get("input_artifacts", []),
                output_artifacts=sbp.get("output_artifacts", []),
                assumptions=sbp.get("assumptions", [])
            ))
        
        return SBPGenerationResponse(sbps=sbp_items)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"SBP generation failed: {str(e)}")

@app.post("/api/generate-questions", response_model=QuestionGenerationResponse)
async def generate_questions(request: QuestionGenerationRequest):
    """
    Step 3: Generate clarifying questions for selected SBPs.
    """
    try:
        flow_instance = SimpleLangGraph()
        
        # Set industry_json if provided
        if request.industry_json:
            flow_instance.outputs.industry_json = request.industry_json
        
        # Find selected SBPs from all_sbps
        selected_sbps = [
            sbp for sbp in request.all_sbps
            if sbp.get("id") in request.selected_sbp_ids
        ]
        
        if not selected_sbps:
            raise HTTPException(status_code=400, detail="No matching SBPs found for selected IDs")
        
        questions = flow_instance.run_questions(request.high_level_prompt, selected_sbps)
        
        # Convert to response model
        question_items = []
        for q in questions:
            question_items.append(QuestionItem(
                id=q.get("id", ""),
                question=q.get("question", ""),
                rationale=q.get("rationale", ""),
                required=q.get("required", False)
            ))
        
        return QuestionGenerationResponse(questions=question_items)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Question generation failed: {str(e)}")

@app.post("/api/generate-testcases", response_model=TestCaseGenerationResponse)
async def generate_testcases(request: TestCaseGenerationRequest):
    """
    Step 4: Generate end-to-end test cases for selected SBPs.
    """
    try:
        flow_instance = SimpleLangGraph()
        
        # Set industry_json and erp_vendor if provided
        if request.industry_json:
            flow_instance.outputs.industry_json = request.industry_json
        flow_instance.outputs.erp_vendor = request.erp_vendor
        
        testcases = flow_instance.run_testcases(
            request.high_level_prompt,
            request.selected_sbps,
            request.answers_to_questions
        )
        
        # Convert to response model
        testcase_items = []
        for tc in testcases:
            testcase_items.append(TestCaseItem(
                id=tc.get("id", ""),
                title=tc.get("title", ""),
                related_sbp_ids=tc.get("related_sbp_ids", []),
                priority=tc.get("priority", "Medium"),
                test_type=tc.get("test_type", "E2E"),
                preconditions=tc.get("preconditions", []),
                steps=tc.get("steps", []),
                expected_results=tc.get("expected_results", []),
                test_data_examples=tc.get("test_data_examples", []),
                acceptance_criteria=tc.get("acceptance_criteria", ""),
                estimated_time_minutes=tc.get("estimated_time_minutes", 0)
            ))
        
        return TestCaseGenerationResponse(testcases=testcase_items)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Test case generation failed: {str(e)}")

@app.post("/api/full-workflow", response_model=FullWorkflowResponse)
async def full_workflow(request: FullWorkflowRequest):
    """
    Execute the complete workflow in one call:
    1. Detect industry
    2. Generate SBPs
    3. Generate questions
    4. Generate test cases (if SBPs are selected)
    """
    try:
        flow_instance = SimpleLangGraph()
        
        # Step 1: Industry detection
        industry_json = flow_instance.run_industry(request.high_level_prompt)
        industry = extract_industry_value(industry_json, "industry", "Unknown")
        industry_code = extract_industry_value(industry_json, "industry_code")
        confidence = extract_industry_value(industry_json, "confidence", 0.0)
        keywords = extract_industry_value(industry_json, "keywords", [])
        assumptions = extract_industry_value(industry_json, "assumptions", [])
        
        industry_response = IndustryDetectionResponse(
            industry=str(industry),
            industry_code=str(industry_code) if industry_code else None,
            confidence=float(confidence),
            keywords=[str(k) for k in keywords] if isinstance(keywords, list) else [],
            assumptions=[str(a) for a in assumptions] if isinstance(assumptions, list) else []
        )
        
        # Step 2: Generate SBPs
        sbps = flow_instance.run_sbps(
            request.high_level_prompt,
            request.erp_vendor,
            request.max_sbps
        )
        
        sbp_items = []
        for sbp in sbps:
            sbp_items.append(SBPItem(
                id=sbp.get("id", ""),
                title=sbp.get("title", ""),
                description=sbp.get("description", ""),
                erp_modules=sbp.get("erp_modules", []),
                priority=sbp.get("priority", "Medium"),
                complexity=sbp.get("complexity", "Medium"),
                estimated_effort_days=sbp.get("estimated_effort_days", 0),
                input_artifacts=sbp.get("input_artifacts", []),
                output_artifacts=sbp.get("output_artifacts", []),
                assumptions=sbp.get("assumptions", [])
            ))
        
        # Step 3: Generate questions
        selected_sbps_for_questions = sbps if not request.selected_sbp_ids else [
            s for s in sbps if s.get("id") in request.selected_sbp_ids
        ]
        
        questions = []
        if selected_sbps_for_questions:
            questions_raw = flow_instance.run_questions(request.high_level_prompt, selected_sbps_for_questions)
            questions = [
                QuestionItem(
                    id=q.get("id", ""),
                    question=q.get("question", ""),
                    rationale=q.get("rationale", ""),
                    required=q.get("required", False)
                )
                for q in questions_raw
            ]
        
        # Step 4: Generate test cases
        selected_sbps_for_testcases = sbps if not request.selected_sbp_ids else [
            s for s in sbps if s.get("id") in request.selected_sbp_ids
        ]
        
        testcases = []
        if selected_sbps_for_testcases:
            testcases_raw = flow_instance.run_testcases(
                request.high_level_prompt,
                selected_sbps_for_testcases,
                request.answers_to_questions
            )
            testcases = [
                TestCaseItem(
                    id=tc.get("id", ""),
                    title=tc.get("title", ""),
                    related_sbp_ids=tc.get("related_sbp_ids", []),
                    priority=tc.get("priority", "Medium"),
                    test_type=tc.get("test_type", "E2E"),
                    preconditions=tc.get("preconditions", []),
                    steps=tc.get("steps", []),
                    expected_results=tc.get("expected_results", []),
                    test_data_examples=tc.get("test_data_examples", []),
                    acceptance_criteria=tc.get("acceptance_criteria", ""),
                    estimated_time_minutes=tc.get("estimated_time_minutes", 0)
                )
                for tc in testcases_raw
            ]
        
        return FullWorkflowResponse(
            industry=industry_response,
            sbps=sbp_items,
            questions=questions,
            testcases=testcases
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Full workflow failed: {str(e)}")

@app.post("/api/generate-plantuml", response_model=PlantUMLGenerationResponse)
async def generate_plantuml(request: PlantUMLGenerationRequest):
    """
    Generate PlantUML diagram code from test cases using LLM.
    """
    try:
        # Build prompt for PlantUML generation
        testcases_summary = []
        for tc in request.testcases:
            testcases_summary.append({
                "id": tc.get("id", ""),
                "title": tc.get("title", ""),
                "steps": tc.get("steps", []),
                "preconditions": tc.get("preconditions", []),
                "expected_results": tc.get("expected_results", []),
                "related_sbp_ids": tc.get("related_sbp_ids", [])
            })
        
        prompt = (
            SYSTEM_BASE + "\n\n"
            f"TASK: Generate PlantUML diagram code for the following test cases.\n\n"
            f"Diagram Type: {request.diagram_type}\n\n"
            f"Test Cases:\n{json.dumps(testcases_summary, indent=2)}\n\n"
            "INSTRUCTIONS:\n"
            "- Generate valid PlantUML code that visualizes the test case workflow.\n"
            "- For sequence diagrams: Show interactions between actors/components.\n"
            "- For activity diagrams: Show the flow of steps and decision points.\n"
            "- For flowcharts: Show the process flow from start to end.\n"
            "- Include all test steps, preconditions, and expected results.\n"
            "- Use proper PlantUML syntax with @startuml and @enduml tags.\n"
            "- Make the diagram clear, readable, and well-structured.\n"
            "- Use appropriate colors and styling for better visualization.\n\n"
            "Return ONLY the PlantUML code, starting with @startuml and ending with @enduml.\n"
            "Do not include any markdown code blocks, explanations, or additional text."
        )
        
        # Call LLM to generate PlantUML code
        from agentic import get_llm
        from langchain_core.prompts import PromptTemplate
        
        llm = get_llm()
        prompt_template = PromptTemplate.from_template("{context}")
        chain = prompt_template | llm
        resp = chain.invoke({"context": prompt})
        
        # Extract content
        if hasattr(resp, 'content'):
            plantuml_code = resp.content
        elif isinstance(resp, str):
            plantuml_code = resp
        else:
            plantuml_code = str(resp)
        
        # Clean up the response - remove markdown code blocks if present
        plantuml_code = plantuml_code.strip()
        if "```" in plantuml_code:
            # Remove markdown code blocks
            import re
            match = re.search(r'```(?:plantuml|puml)?\s*\n?(.*?)```', plantuml_code, re.DOTALL)
            if match:
                plantuml_code = match.group(1).strip()
            else:
                plantuml_code = plantuml_code.replace("```plantuml", "").replace("```puml", "").replace("```", "").strip()
        
        # Ensure it starts with @startuml and ends with @enduml
        if not plantuml_code.startswith("@startuml"):
            plantuml_code = "@startuml\n" + plantuml_code
        if not plantuml_code.endswith("@enduml"):
            plantuml_code = plantuml_code + "\n@enduml"
        
        return PlantUMLGenerationResponse(
            plantuml_code=plantuml_code,
            message="PlantUML code generated successfully"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"PlantUML generation failed: {str(e)}")

@app.post("/api/render-plantuml")
async def render_plantuml(request: PlantUMLRenderRequest):
    """
    Render PlantUML code to PNG image and return it.
    """
    try:
        # Create temporary directory for output
        temp_dir = tempfile.mkdtemp()
        filename_base = "diagram"
        
        # Render PlantUML to PNG
        png_path = render_plantuml_from_text(request.plantuml_code, temp_dir, filename_base)
        
        # Read the PNG file and return it
        if not Path(png_path).exists():
            raise HTTPException(status_code=500, detail="Failed to generate PNG image")
        
        # Read file content
        with open(png_path, "rb") as f:
            image_data = f.read()
        
        return Response(
            content=image_data,
            media_type="image/png",
            headers={"Content-Disposition": "inline; filename=diagram.png"}
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"PlantUML rendering failed: {str(e)}")

@app.post("/api/generate-and-render-plantuml")
async def generate_and_render_plantuml(request: PlantUMLGenerationRequest):
    """
    Generate PlantUML code from test cases and render it to PNG in one call.
    Returns the PNG image.
    """
    try:
        # First generate PlantUML code
        plantuml_response = await generate_plantuml(request)
        plantuml_code = plantuml_response.plantuml_code
        
        # Then render it
        render_request = PlantUMLRenderRequest(plantuml_code=plantuml_code)
        return await render_plantuml(render_request)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"PlantUML generation and rendering failed: {str(e)}")

@app.post("/api/edit-plantuml", response_model=PlantUMLGenerationResponse)
async def edit_plantuml(request: PlantUMLEditRequest):
    """
    Edit existing PlantUML code based on user's edit prompt.
    Takes the original PlantUML code and edit instructions, generates modified code.
    """
    try:
        prompt = (
            SYSTEM_BASE + "\n\n"
            f"TASK: Edit the following PlantUML diagram code based on the user's edit instructions.\n\n"
            f"Diagram Type: {request.diagram_type}\n\n"
            f"ORIGINAL PlantUML Code:\n```plantuml\n{request.plantuml_code}\n```\n\n"
            f"USER EDIT INSTRUCTIONS:\n{request.edit_prompt}\n\n"
            "INSTRUCTIONS:\n"
            "- Modify the PlantUML code according to the user's edit instructions.\n"
            "- Maintain valid PlantUML syntax with @startuml and @enduml tags.\n"
            "- Preserve the overall structure unless the edit requires structural changes.\n"
            "- Apply the requested changes accurately while keeping the diagram readable.\n"
            "- Use appropriate colors and styling for better visualization.\n"
            "- If the edit instructions are unclear, make reasonable assumptions and document them.\n\n"
            "Return ONLY the modified PlantUML code, starting with @startuml and ending with @enduml.\n"
            "Do not include any markdown code blocks, explanations, or additional text."
        )
        
        # Call LLM to generate edited PlantUML code
        from agentic import get_llm
        from langchain_core.prompts import PromptTemplate
        
        llm = get_llm()
        prompt_template = PromptTemplate.from_template("{context}")
        chain = prompt_template | llm
        resp = chain.invoke({"context": prompt})
        
        # Extract content
        if hasattr(resp, 'content'):
            plantuml_code = resp.content
        elif isinstance(resp, str):
            plantuml_code = resp
        else:
            plantuml_code = str(resp)
        
        # Clean up the response - remove markdown code blocks if present
        plantuml_code = plantuml_code.strip()
        if "```" in plantuml_code:
            # Remove markdown code blocks
            import re
            match = re.search(r'```(?:plantuml|puml)?\s*\n?(.*?)```', plantuml_code, re.DOTALL)
            if match:
                plantuml_code = match.group(1).strip()
            else:
                plantuml_code = plantuml_code.replace("```plantuml", "").replace("```puml", "").replace("```", "").strip()
        
        # Ensure it starts with @startuml and ends with @enduml
        if not plantuml_code.startswith("@startuml"):
            plantuml_code = "@startuml\n" + plantuml_code
        if not plantuml_code.endswith("@enduml"):
            plantuml_code = plantuml_code + "\n@enduml"
        
        return PlantUMLGenerationResponse(
            plantuml_code=plantuml_code,
            message="PlantUML code edited successfully"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"PlantUML editing failed: {str(e)}")

@app.post("/api/edit-and-render-plantuml")
async def edit_and_render_plantuml(request: PlantUMLEditRequest):
    """
    Edit PlantUML code and render it to PNG in one call.
    Returns the PNG image.
    """
    try:
        # First edit PlantUML code
        edit_response = await edit_plantuml(request)
        plantuml_code = edit_response.plantuml_code
        
        # Then render it
        render_request = PlantUMLRenderRequest(plantuml_code=plantuml_code)
        return await render_plantuml(render_request)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"PlantUML editing and rendering failed: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

