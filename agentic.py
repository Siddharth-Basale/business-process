#!/usr/bin/env python3
"""
erp_agent_terminal.py

Single-file terminal agent that:
- Accepts a high-level prompt and ERP vendor.
- Detects industry.
- Generates Standard Business Processes (SBPs) mapped to ERP vendor.
- Presents SBPs for user selection.
- Generates up to 5 clarifying questions (optional).
- Generates end-to-end test cases for selected SBPs.

Uses LangChain (LLM calls). Attempts to use langgraph if installed;
otherwise uses a lightweight local flow orchestrator.

Author: Generated for the user. Direct, no fluff.
"""

import os
import json
import time
import sys
import re
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from rich import print as rprint
from rich.console import Console
from rich.table import Table


from langchain_openai import ChatOpenAI
from langchain_core.prompts import PromptTemplate


# JSON schema validation
try:
    from jsonschema import validate, ValidationError
except Exception:
    rprint("[yellow]Warning:[/yellow] jsonschema not installed. Install for stricter validation: pip install jsonschema")
    validate = None
    ValidationError = Exception



console = Console()


# ---------------------------
# CONFIG / PROMPT SCHEMAS
# ---------------------------
MODEL_NAME = "gpt-4"  # change if needed
DEFAULT_TEMPERATURE = 0.0
# DEFAULT_MAX_TOKENS = None  # No token limit - let model generate full output

# Schemas used in prompts (kept short for LLM context)
# 
# INDUSTRY_SCHEMA - Industry Detection Output Explanation:
# =========================================================
# The industry detection step analyzes the user's high-level business prompt and returns:
#
# 1. "industry" (string, REQUIRED):
#    - The identified industry name (e.g., "Sporting Goods Stores", "Manufacturing", "Healthcare")
#    - Used to tailor ERP module recommendations and business processes
#    - Should match standard industry classifications (NAICS/SIC codes when possible)
#
# 2. "industry_code" (string or null, OPTIONAL):
#    - Standard industry classification code (e.g., NAICS code like "451110" for Sporting Goods Stores)
#    - Can be null if no specific code is identified
#    - Helps with precise industry matching and regulatory compliance mapping
#    - Format: Usually 4-6 digit codes (NAICS: 4-6 digits, SIC: 4 digits)
#
# 3. "confidence" (number, REQUIRED):
#    - Confidence score between 0.0 and 1.0 (0 = no confidence, 1.0 = very confident)
#    - Indicates how certain the model is about the industry classification
#    - Values to interpret:
#      * 0.9-1.0: Very high confidence, clear industry indicators
#      * 0.7-0.9: High confidence, mostly clear indicators
#      * 0.5-0.7: Moderate confidence, some ambiguity
#      * <0.5: Low confidence, may need manual review
#    - Used downstream to weight SBP recommendations
#
# 4. "keywords" (array of strings, REQUIRED):
#    - Key terms/phrases extracted from the prompt that led to this industry classification
#    - Examples: ["owner", "franchise", "distribute", "sports equipment", "trophies", "200+ shops"]
#    - Helps explain WHY this industry was chosen
#    - Useful for debugging and transparency
#    - Can be used to refine prompts if classification seems wrong
#
# 5. "assumptions" (array of strings, REQUIRED):
#    - Any assumptions made when the prompt lacks clear information
#    - Examples: ["Assumed B2C retail model", "Assumed standard inventory management"]
#    - Empty array [] means no significant assumptions were needed
#    - Important for understanding limitations and potential gaps in the analysis
#    - These assumptions flow into subsequent SBP generation
#
# SIGNIFICANCE:
# - This output is the FIRST step in the ERP agent workflow
# - It determines which ERP modules and business processes are relevant
# - Low confidence or many assumptions may indicate the prompt needs more detail
# - The industry name is passed to SBP generation to create industry-specific processes
INDUSTRY_SCHEMA = {
    "type": "object",
    "properties": {
        "industry": {"type": "string"},
        "industry_code": {"type": ["string", "null"]},
        "confidence": {"type": "number"},
        "keywords": {"type": "array"},
        "assumptions": {"type": "array"}
    },
    "required": ["industry","confidence","keywords","assumptions"]
}

SBP_SCHEMA_EXPLANATION = """
Return a JSON array of objects. Each object:
{
  "id": "sbp_<short>",
  "title":"string (1-6 words)",
  "description":"1-2 line string",
  "erp_modules":["string"],
  "priority":"High|Medium|Low",
  "complexity":"Low|Medium|High",
  "estimated_effort_days":0,
  "input_artifacts":["string"],
  "output_artifacts":["string"],
  "assumptions":["string"]
}
"""

QUESTION_SCHEMA_EXPLANATION = """
Return a JSON array of up to 5 objects:
{ "id":"q1", "question":"single sentence", "rationale":"one line", "required":true|false }
"""

TESTCASE_SCHEMA_EXPLANATION = """
Return a JSON array of test cases:
{
 "id":"tc_<short>",
 "title":"string",
 "related_sbp_ids":["sbp_x"],
 "priority":"High|Medium|Low",
 "test_type":"Functional|Integration|E2E|Regression",
 "preconditions":["string"],
 "steps":["ordered step strings"],
 "expected_results":["string"],
 "test_data_examples":[{"field":"value"}],
 "acceptance_criteria":"string",
 "estimated_time_minutes":0
}
"""

SYSTEM_BASE = (
    "You are an expert Business-Process Designer and ERP architect. "
    "Produce conservative, deterministic, machine-parseable JSON outputs only. "
    "If data is missing set assumptions array and do not ask freeform followups."
)

# ---------------------------
# HELPERS
# ---------------------------
def get_llm():
    api_key = os.environ.get("OPENAI_API_KEY") or os.environ.get("OPENAI_APIKEY")
    if not api_key:
        rprint("[red]ERROR:[/red] OPENAI_API_KEY environment variable not set.")
        sys.exit(1)


    # No max_tokens restriction - allows full output generation
    return ChatOpenAI(model=MODEL_NAME, temperature=DEFAULT_TEMPERATURE)

llm = get_llm()

def safe_json_loads(s: str) -> Any:
    """
    Attempt to extract JSON from LLM response. Try common fixes.
    """
    if not s:
        raise ValueError("Empty response from LLM")
    
    s = s.strip()
    # If content is wrapped in triple backticks, extract content between them
    if "```" in s:
        # Try to extract JSON from markdown code blocks
        # Match ```json ... ``` or ``` ... ```
        json_match = re.search(r'```(?:json)?\s*\n?(.*?)```', s, re.DOTALL)
        if json_match:
            s = json_match.group(1).strip()
        else:
            # Just remove the backticks if no match
            s = s.replace("```json", "").replace("```", "").strip()
    
    # find first { or [
    json_start_chars = []
    if s.find("{") != -1:
        json_start_chars.append(s.find("{"))
    if s.find("[") != -1:
        json_start_chars.append(s.find("["))
    
    if not json_start_chars:
        raise ValueError("No JSON object or array found in response. Raw output: " + s[:500])
    
    first_idx = min(json_start_chars)
    s_cut = s[first_idx:]
    
    # try direct loads
    try:
        return json.loads(s_cut)
    except Exception:
        # attempt to find last matching bracket
        for end_char in ["}", "]"]:
            last_idx = s_cut.rfind(end_char)
            if last_idx != -1:
                try:
                    return json.loads(s_cut[:last_idx+1])
                except Exception:
                    continue
    # last ditch: try to evaluate (risky) - avoid eval; raise instead
    raise ValueError("Unable to parse JSON from model output. Raw output head: " + s[:500])

def call_llm_with_schema(prompt_text: str, retry_once: bool = True) -> Any:
    """
    Use LangChain to call LLM with a prompt, parse JSON, retry once with 'Return JSON only' if needed.
    """
    # New LangChain API
    prompt = PromptTemplate.from_template("{context}")
    chain = prompt | llm
    resp = chain.invoke({"context": prompt_text})
    # ChatOpenAI returns AIMessage, extract content
    if hasattr(resp, 'content'):
        resp = resp.content
    elif isinstance(resp, str):
        resp = resp
    else:
        resp = str(resp)
    
    try:
        return safe_json_loads(resp)
    except Exception as e:
        if retry_once:
            # retry with stricter instruction appended
            prompt_text2 = prompt_text + "\n\nReturn JSON ONLY with no extra text."
            resp2 = chain.invoke({"context": prompt_text2})
            if hasattr(resp2, 'content'):
                resp2 = resp2.content
            elif not isinstance(resp2, str):
                resp2 = str(resp2)
            try:
                return safe_json_loads(resp2)
            except Exception as e2:
                raise ValueError("Failed to parse JSON after retry. Last raw output:\n" + resp2[:2000])
        else:
            raise

# ---------------------------
# PROMPT BUILDERS
# ---------------------------
def build_industry_prompt(high_level_prompt: str) -> str:
    return (
        SYSTEM_BASE + "\n\n"
        "TASK: Detect the single best industry domain for the prompt below.\n\n"
        f"USER_PROMPT: {high_level_prompt}\n\n"
        "INSTRUCTIONS:\n"
        "- Identify the industry using standard NAICS (North American Industry Classification System) codes.\n"
        "- The industry_code MUST be a valid 4-6 digit NAICS code (e.g., '451110' for Sporting Goods Stores, '311811' for Retail Bakeries).\n"
        "- Use official NAICS industry names and codes only. Do not invent or approximate codes.\n"
        "- If you cannot determine a specific NAICS code with high confidence, set industry_code to null.\n"
        "- The industry name should match the official NAICS industry title.\n"
        "- Be consistent: the same business description should always produce the same industry and code.\n\n"
        "IMPORTANT: Return ACTUAL DATA VALUES, not a JSON Schema definition.\n"
        "Return a JSON object with the actual values, for example:\n"
        '{"industry": "Electronic Shopping and Mail-Order Houses", "industry_code": "454110", "confidence": 0.9, "keywords": ["ecommerce", "website"], "assumptions": []}\n\n'
        "Return JSON only with keys: industry, industry_code (valid NAICS code or null), confidence (0-1), keywords (array), assumptions (array)."
    )

def build_sbp_prompt(industry: str, erp_vendor: str, context: str, max_sbps: int=8) -> str:
    return (
        SYSTEM_BASE + "\n\n"
        f"Industry: {industry}\nERP vendor: {erp_vendor}\nContext: {context}\nMax SBPs: {max_sbps}\n\n"
        "TASK: Generate up to max_sbps Standard Business Processes mapped to the ERP vendor modules.\n"
        "Output schema explanation:\n" + SBP_SCHEMA_EXPLANATION + "\n\nReturn JSON array only."
    )

def build_question_prompt(industry: str, selected_sbps: List[Dict[str,Any]], context: str) -> str:
    sbp_ids = [s.get("id") for s in selected_sbps]
    return (
        SYSTEM_BASE + "\n\n"
        f"Industry: {industry}\nSelected SBP IDs: {sbp_ids}\nContext: {context}\n\n"
        "TASK: Generate up to 5 clarifying questions to improve solution quality.\n"
        "Schema explanation:\n" + QUESTION_SCHEMA_EXPLANATION + "\n\nReturn JSON array only."
    )

def build_testcase_prompt(selected_sbps: List[Dict[str,Any]], answers_to_questions: Dict[str,str], context: str, industry_json: dict, erp_vendor: str, coverage: str="end-to-end") -> str:
    sbp_ids = [s.get("id") for s in selected_sbps]
    
    # Extract industry information
    industry = extract_industry_value(industry_json, "industry", "Unknown")
    industry_code = extract_industry_value(industry_json, "industry_code")
    industry_keywords = extract_industry_value(industry_json, "keywords", [])
    
    # Format full SBP details for context
    sbp_details = []
    for sbp in selected_sbps:
        sbp_details.append({
            "id": sbp.get("id"),
            "title": sbp.get("title"),
            "description": sbp.get("description"),
            "erp_modules": sbp.get("erp_modules", []),
            "priority": sbp.get("priority"),
            "complexity": sbp.get("complexity")
        })
    
    return (
        SYSTEM_BASE + "\n\n"
        f"Industry: {industry}"
        + (f" (Code: {industry_code})" if industry_code else "")
        + (f"\nIndustry Keywords: {', '.join(industry_keywords)}" if industry_keywords else "")
        + f"\nERP Vendor: {erp_vendor}"
        + f"\nSelected SBPs ({len(selected_sbps)} total):\n{json.dumps(sbp_details, indent=2)}"
        + f"\n\nClarifying Questions & Answers:\n{json.dumps(answers_to_questions, indent=2)}"
        + f"\n\nOriginal Business Context: {context}"
        + f"\n\nCoverage Type: {coverage}\n\n"
        + "TASK: Generate comprehensive end-to-end test cases for ALL selected SBPs listed above.\n"
        + f"CRITICAL: You must generate at least one test case for EACH of the {len(selected_sbps)} selected SBPs.\n"
        + "Each test case should reference one or more SBP IDs in the related_sbp_ids field.\n"
        + "Ensure complete coverage - every SBP ID in the list above must have at least one corresponding test case.\n"
        + "Test cases should be detailed, realistic, and aligned with the ERP vendor modules and industry context.\n"
        + "Schema explanation:\n" + TESTCASE_SCHEMA_EXPLANATION + "\n\nReturn JSON array only."
    )

# ---------------------------
# Simple LangGraph-like Orchestrator
# ---------------------------
@dataclass
class FlowOutputs:
    industry_json: Optional[dict] = None
    sbps: Optional[List[dict]] = None
    questions: Optional[List[dict]] = None
    testcases: Optional[List[dict]] = None
    erp_vendor: Optional[str] = None

class SimpleLangGraph:
    """
    Minimal orchestrator that runs nodes in order.
    If real langgraph is available and user wants it, this file can be adapted.
    """
    def __init__(self):
        self.outputs = FlowOutputs()

    def run_industry(self, high_level_prompt: str):
        prompt = build_industry_prompt(high_level_prompt)
        obj = call_llm_with_schema(prompt)
        # Basic validation
        if not isinstance(obj, dict):
            raise ValueError("Industry detection must return a JSON object.")
        self.outputs.industry_json = obj
        return obj

    def run_sbps(self, high_level_prompt: str, erp_vendor: str, max_sbps: int=8):
        industry = extract_industry_value(self.outputs.industry_json or {}, "industry", "Unknown")
        prompt = build_sbp_prompt(industry, erp_vendor, high_level_prompt, max_sbps)
        obj = call_llm_with_schema(prompt)
        if not isinstance(obj, list):
            raise ValueError("SBP generator must return a JSON array.")
        self.outputs.sbps = obj
        self.outputs.erp_vendor = erp_vendor  # Store for later use
        return obj

    def run_questions(self, high_level_prompt: str, selected_sbps: List[dict]):
        industry = extract_industry_value(self.outputs.industry_json or {}, "industry", "Unknown")
        prompt = build_question_prompt(industry, selected_sbps, high_level_prompt)
        obj = call_llm_with_schema(prompt)
        if not isinstance(obj, list):
            raise ValueError("Question generator must return a JSON array.")
        self.outputs.questions = obj
        return obj

    def run_testcases(self, high_level_prompt: str, selected_sbps: List[dict], answers: Dict[str,str]):
        industry_json = self.outputs.industry_json or {}
        erp_vendor = self.outputs.erp_vendor or "Unknown"
        prompt = build_testcase_prompt(selected_sbps, answers, high_level_prompt, industry_json, erp_vendor, coverage="end-to-end")
        obj = call_llm_with_schema(prompt)
        if not isinstance(obj, list):
            raise ValueError("Test case generator must return a JSON array.")
        self.outputs.testcases = obj
        return obj

# ---------------------------
# CLI / Interaction
# ---------------------------
def extract_industry_value(industry_json: dict, key: str, default=None):
    """
    Extract a value from industry_json, handling multiple formats:
    1. Direct format: {"industry": "value"}
    2. Schema with value: {"properties": {"industry": {"value": "..."}}}
    3. Schema with const: {"properties": {"industry": {"const": "..."}}}
    4. Schema with items (for arrays): {"properties": {"keywords": {"items": [{"const": "..."}]}}}
    """
    if not industry_json:
        return default
    
    # Handle schema-like structure (if LLM returns properties with type/value/const)
    if "properties" in industry_json and isinstance(industry_json.get("properties"), dict):
        props = industry_json["properties"]
        prop = props.get(key)
        
        if isinstance(prop, dict):
            # Check for "value" field
            if "value" in prop:
                return prop["value"]
            # Check for "const" field (JSON Schema format)
            elif "const" in prop:
                return prop["const"]
            # Check for "items" array (for keywords/assumptions)
            elif "items" in prop:
                items = prop["items"]
                if isinstance(items, list):
                    # Extract const values from array items
                    result = []
                    for item in items:
                        if isinstance(item, dict):
                            if "const" in item:
                                result.append(item["const"])
                            elif "value" in item:
                                result.append(item["value"])
                            else:
                                result.append(str(item))
                        else:
                            result.append(str(item))
                    return result
                elif isinstance(items, dict):
                    # Single item schema
                    if "const" in items:
                        return [items["const"]]
                    elif "value" in items:
                        return [items["value"]]
            # If prop is a dict but has no value/const, return the whole dict (fallback)
            elif prop:
                return prop
        elif prop is not None:
            return prop
        return default
    else:
        # Direct format
        return industry_json.get(key, default)

def print_industry_result(industry_json: dict):
    """
    Display industry detection results in a formatted, easy-to-read table.
    Explains what each value means and its significance.
    Handles both direct JSON format and schema-like format from LLM.
    """
    t = Table(show_header=True, header_style="bold", title="Industry Detection Results")
    t.add_column("Field", style="cyan", width=20)
    t.add_column("Value", style="green")
    t.add_column("Interpretation", style="dim", width=50)
    
    # Extract values using helper function (handles both formats)
    industry = extract_industry_value(industry_json, "industry", "Unknown")
    industry_code = extract_industry_value(industry_json, "industry_code")
    confidence = extract_industry_value(industry_json, "confidence", 0.0)
    keywords = extract_industry_value(industry_json, "keywords", [])
    assumptions = extract_industry_value(industry_json, "assumptions", [])
    
    # Normalize values and ensure they're renderable strings
    if industry is None or isinstance(industry, dict):
        industry = "Unknown"
    else:
        industry = str(industry)
    
    if industry_code is None or industry_code == "" or isinstance(industry_code, dict):
        industry_code = "Not provided"
    else:
        industry_code = str(industry_code)
    
    if not isinstance(confidence, (int, float)):
        confidence = 0.0
    
    # Ensure keywords and assumptions are lists of strings
    if not isinstance(keywords, list):
        keywords = []
    else:
        # Convert any non-string items to strings
        keywords = [str(k) if not isinstance(k, (dict, list)) else json.dumps(k) for k in keywords]
    
    if not isinstance(assumptions, list):
        assumptions = []
    else:
        # Convert any non-string items to strings
        assumptions = [str(a) if not isinstance(a, (dict, list)) else json.dumps(a) for a in assumptions]
    
    # Confidence interpretation
    if confidence >= 0.9:
        conf_text = "Very High - Clear industry indicators"
        conf_style = "green"
    elif confidence >= 0.7:
        conf_text = "High - Mostly clear indicators"
        conf_style = "yellow"
    elif confidence >= 0.5:
        conf_text = "Moderate - Some ambiguity present"
        conf_style = "yellow"
    else:
        conf_text = "Low - May need manual review"
        conf_style = "red"
    
    t.add_row("Industry", industry, "The identified business industry domain")
    t.add_row("Industry Code", industry_code, "Standard classification code (NAICS/SIC)")
    t.add_row("Confidence", f"{confidence:.2f}", f"[{conf_style}]{conf_text}[/{conf_style}]")
    t.add_row("Keywords", ", ".join(keywords) if keywords else "None", "Terms that led to this classification")
    t.add_row("Assumptions", ", ".join(assumptions) if assumptions else "None", "Assumptions made (if any)")
    
    console.print(t)
    console.print("\n[dim]💡 Tip: Low confidence or many assumptions may indicate your prompt needs more detail.[/dim]\n")

def print_sbps_table(sbps: List[dict]):
    t = Table(show_header=True, header_style="bold")
    t.add_column("Index", width=6)
    t.add_column("ID", style="cyan", width=18)
    t.add_column("Title", style="green")
    t.add_column("ERP Modules", style="magenta")
    t.add_column("Priority/Complexity", width=18)
    t.add_column("Effort (days)", justify="right")
    for idx, s in enumerate(sbps, start=1):
        t.add_row(
            str(idx),
            s.get("id",""),
            s.get("title",""),
            ", ".join(s.get("erp_modules",[])) if s.get("erp_modules") else "",
            f"{s.get('priority','')}/{s.get('complexity','')}",
            str(s.get("estimated_effort_days", "")),
        )
    console.print(t)

def print_questions(questions: List[dict]):
    t = Table(show_header=True, header_style="bold")
    t.add_column("ID", width=6)
    t.add_column("Required", width=9)
    t.add_column("Question")
    t.add_column("Rationale", style="dim")
    for q in questions:
        t.add_row(q.get("id",""), str(q.get("required",False)), q.get("question",""), q.get("rationale",""))
    console.print(t)

def print_testcases(testcases: List[dict]):
    for tc in testcases:
        console.rule(f"Testcase {tc.get('id','')}: {tc.get('title','')}")
        console.print(json.dumps(tc, indent=2))

def interactive_run():
    console.rule("ERP Agent - Terminal Mode")
    high_level_prompt = console.input("[bold]Enter high-level business prompt:[/bold] ").strip()
    if not high_level_prompt:
        rprint("[red]Input required. Exiting.[/red]")
        return
    erp_vendor = console.input("ERP vendor (SAP/Oracle/Microsoft D365/Other) [SAP]: ").strip() or "SAP"
    max_sbps_in = console.input("Max SBPs to generate [6]: ").strip()
    try:
        max_sbps = int(max_sbps_in) if max_sbps_in else 6
    except:
        max_sbps = 6

    flow = SimpleLangGraph()

    # 1. Industry detection
    console.print("\n[bold]1) Detecting industry...[/bold]")
    try:
        industry_json = flow.run_industry(high_level_prompt)
        console.print("\n[green]Industry detection result:[/green]")
        # Validate that industry_json is a dict
        if not isinstance(industry_json, dict):
            rprint(f"[red]Invalid industry detection result: expected dict, got {type(industry_json)}[/red]")
            console.print(f"[dim]Raw output: {industry_json}[/dim]")
            return
        print_industry_result(industry_json)
        # Also show raw JSON for technical users
        console.print("[dim]Raw JSON output:[/dim]")
        console.print(json.dumps(industry_json, indent=2))
    except Exception as e:
        rprint(f"[red]Failed industry detection:[/red] {e}")
        import traceback
        console.print(f"[dim]{traceback.format_exc()}[/dim]")
        return

    # 2. SBP generation
    console.print("\n[bold]2) Generating SBPs...[/bold]")
    try:
        sbps = flow.run_sbps(high_level_prompt, erp_vendor, max_sbps)
        if not sbps:
            rprint("[red]No SBPs returned.[/red]")
            return
        print_sbps_table(sbps)
    except Exception as e:
        rprint(f"[red]Failed SBP generation:[/red] {e}")
        return

    # 3. User selects SBPs
    pick = console.input("\nSelect SBP indices (comma-separated) or 'all' [all]: ").strip() or "all"
    if pick.lower() == "all":
        selected = sbps
    else:
        try:
            idxs = [int(x.strip()) for x in pick.split(",") if x.strip()]
            selected = [sbps[i-1] for i in idxs]
        except Exception:
            rprint("[red]Invalid selection. Defaulting to all.[/red]")
            selected = sbps

    console.print(f"[bold]Selected {len(selected)} SBPs.[/bold]")

    # 4. Question generation (optional)
    console.print("\n[bold]3) Generating clarifying questions (up to 5)...[/bold]")
    try:
        questions = flow.run_questions(high_level_prompt, selected)
        if questions:
            print_questions(questions)
            # Ask user if they want to answer
            do_ans = console.input("\nAnswer questions now? (y/N) [N]: ").strip().lower() or "n"
            answers = {}
            if do_ans == "y":
                for q in questions:
                    ans = console.input(f"{q.get('id')}. {q.get('question')} >> ").strip()
                    answers[q.get('id')] = ans
        else:
            console.print("[yellow]No questions returned.[/yellow]")
            answers = {}
    except Exception as e:
        rprint(f"[red]Failed question generation:[/red] {e}")
        answers = {}

    # 5. Test-case generation
    console.print("\n[bold]4) Generating end-to-end test cases...[/bold]")
    try:
        testcases = flow.run_testcases(high_level_prompt, selected, answers)
        if testcases:
            print_testcases(testcases)
        else:
            console.print("[yellow]No testcases returned.[/yellow]")
    except Exception as e:
        rprint(f"[red]Failed test-case generation:[/red] {e}")
        return

    console.print("\n[bold green]Done.[/bold green]")

# ---------------------------
# ENTRY POINT
# ---------------------------
if __name__ == "__main__":
    # run interactive flow
    interactive_run()
