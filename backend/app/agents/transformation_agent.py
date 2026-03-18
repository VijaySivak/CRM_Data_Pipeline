import json
from typing import Dict, Any, List
from app.agents.base import call_ai
from app.config import SALESFORCE_SCHEMAS, OUTPUT_DIR, VALID_STAGES, LEAD_STATUSES
from app.audit import log_event


SYSTEM_PROMPT = """You are a Python data transformation expert specializing in CRM data migrations to Salesforce.

Given a mapping specification and source data schema, generate Python transformation code using Pandas.

RULES:
1. Each function must follow this signature: def transform_<entity>(df: pd.DataFrame) -> pd.DataFrame
2. Only use these libraries: pandas, datetime, re, numpy
3. DO NOT use: open, write, os, sys, subprocess, eval, exec, compile, __import__, requests, urllib
4. DO NOT access environment variables or make network calls
5. Handle missing data gracefully with fillna or default values
6. Return the transformed DataFrame

Available helper patterns:
- Split name: df[col].str.split(' ', n=1, expand=True)
- Normalize email: df[col].str.lower().str.strip()
- Normalize phone: df[col].str.replace(r'[^\\d+]', '', regex=True)
- Parse date: pd.to_datetime(df[col], errors='coerce').dt.strftime('%Y-%m-%d')
- Map stage: df[col].map(stage_mapping).fillna('Prospecting')
- Trim: df[col].str.strip()
- Lowercase: df[col].str.lower()

Respond in JSON:
{
  "code": "full python code with all transform functions",
  "explanation": "what the code does",
  "confidence": 0.0-1.0,
  "functions": ["list of function names generated"]
}
"""


def generate_transformation_code(
    mapping_spec: Dict[str, Any],
    profiles: Dict[str, Any],
    classification: Dict[str, Any],
    sample_data: Dict[str, List[Dict]],
) -> Dict[str, Any]:
    user_prompt_parts = [
        "Mapping Specification:",
        json.dumps(mapping_spec, indent=2, default=str),
        "\nData Profiles:",
    ]

    for fname, prof in profiles.items():
        user_prompt_parts.append(f"\nFile: {fname}")
        user_prompt_parts.append(f"  Columns: {list(prof.get('columns', {}).keys())}")
        cls = classification.get(fname, {})
        user_prompt_parts.append(f"  Classification: {cls.get('classification', 'Unknown')}")

    if sample_data:
        user_prompt_parts.append("\nSample Data:")
        for fname, rows in sample_data.items():
            user_prompt_parts.append(f"\n{fname} (first 3 rows):")
            user_prompt_parts.append(json.dumps(rows[:3], default=str))

    user_prompt_parts.append(f"\nValid Salesforce Stages: {VALID_STAGES}")
    user_prompt_parts.append(f"Valid Lead Statuses: {LEAD_STATUSES}")
    user_prompt_parts.append("\nGenerate transformation code for all classified entities.")

    user_prompt = "\n".join(user_prompt_parts)

    try:
        result = call_ai(SYSTEM_PROMPT, user_prompt, expect_json=True)
        log_event("transformation_agent", "code_generated", {
            "confidence": result.get("confidence"),
            "functions": result.get("functions", []),
        })

        # Save transformation code
        code = result.get("code", "")
        _save_code(code)

        return result

    except Exception as e:
        log_event("transformation_agent", "code_generation_failed", {"error": str(e)}, status="error")
        return _fallback_code(mapping_spec, classification)


def _save_code(code: str, version: int = 1):
    code_path = OUTPUT_DIR / f"transformation_code_v{version}.py"
    with open(code_path, "w") as f:
        f.write(code)
    # Also save as latest
    latest_path = OUTPUT_DIR / "transformation_code.py"
    with open(latest_path, "w") as f:
        f.write(code)


def _fallback_code(mapping_spec: Dict, classification: Dict) -> Dict[str, Any]:
    """Generate rule-based fallback transformation code."""
    log_event("transformation_agent", "using_fallback_code")

    code_parts = [
        "import pandas as pd",
        "import numpy as np",
        "import re",
        "from datetime import datetime",
        "",
        "",
        "def _split_name(series):",
        "    parts = series.fillna('').str.strip().str.split(' ', n=1, expand=True)",
        "    first = parts[0] if 0 in parts.columns else pd.Series([''] * len(series))",
        "    last = parts[1] if 1 in parts.columns else pd.Series([''] * len(series))",
        "    return first.fillna(''), last.fillna('Unknown')",
        "",
        "",
        "def _normalize_email(series):",
        "    return series.fillna('').str.lower().str.strip()",
        "",
        "",
        "def _normalize_phone(series):",
        "    return series.fillna('').astype(str).str.replace(r'[^\\d+]', '', regex=True)",
        "",
        "",
        "def _parse_date(series):",
        "    return pd.to_datetime(series, errors='coerce').dt.strftime('%Y-%m-%d').fillna('')",
        "",
        "",
        "STAGE_MAP = {",
        "    'new': 'Prospecting', 'prospecting': 'Prospecting',",
        "    'qualification': 'Qualification', 'qualified': 'Qualification',",
        "    'proposal': 'Proposal/Price Quote', 'negotiation': 'Negotiation/Review',",
        "    'closed won': 'Closed Won', 'won': 'Closed Won', 'closed': 'Closed Won',",
        "    'closed lost': 'Closed Lost', 'lost': 'Closed Lost',",
        "    'needs analysis': 'Needs Analysis', 'value proposition': 'Value Proposition',",
        "}",
        "",
    ]

    mappings = mapping_spec.get("mappings", {})
    functions = []

    for sf_obj, obj_map in mappings.items():
        func_name = f"transform_{sf_obj.lower()}"
        functions.append(func_name)
        field_maps = obj_map.get("field_mappings", {})

        lines = [f"", f"def {func_name}(df: pd.DataFrame) -> pd.DataFrame:", f"    result = pd.DataFrame()"]

        for sf_field, mapping in field_maps.items():
            src = mapping.get("source_column")
            if not src:
                default = mapping.get("default_value", "")
                if default:
                    lines.append(f"    result['{sf_field}'] = '{default}'")
                continue

            if sf_field in ("FirstName",) and "name" in src.lower() and "last" not in src.lower():
                lines.append(f"    if '{src}' in df.columns:")
                lines.append(f"        _fn, _ln = _split_name(df['{src}'])")
                lines.append(f"        result['FirstName'] = _fn")
                lines.append(f"        result['LastName'] = _ln")
            elif sf_field == "Email":
                lines.append(f"    if '{src}' in df.columns:")
                lines.append(f"        result['{sf_field}'] = _normalize_email(df['{src}'])")
            elif sf_field == "Phone":
                lines.append(f"    if '{src}' in df.columns:")
                lines.append(f"        result['{sf_field}'] = _normalize_phone(df['{src}'])")
            elif sf_field in ("CloseDate",):
                lines.append(f"    if '{src}' in df.columns:")
                lines.append(f"        result['{sf_field}'] = _parse_date(df['{src}'])")
            elif sf_field == "StageName":
                lines.append(f"    if '{src}' in df.columns:")
                lines.append(f"        result['{sf_field}'] = df['{src}'].str.lower().str.strip().map(STAGE_MAP).fillna('Prospecting')")
            elif sf_field in ("Amount", "AnnualRevenue"):
                lines.append(f"    if '{src}' in df.columns:")
                lines.append(f"        result['{sf_field}'] = pd.to_numeric(df['{src}'].astype(str).str.replace(r'[\\$,]', '', regex=True), errors='coerce').fillna(0)")
            else:
                lines.append(f"    if '{src}' in df.columns:")
                lines.append(f"        result['{sf_field}'] = df['{src}'].fillna('').astype(str).str.strip()")

        lines.append(f"    return result")
        code_parts.extend(lines)

    code = "\n".join(code_parts)
    _save_code(code)

    return {
        "code": code,
        "explanation": "Fallback rule-based transformation code (AI unavailable)",
        "confidence": 0.5,
        "functions": functions,
    }
