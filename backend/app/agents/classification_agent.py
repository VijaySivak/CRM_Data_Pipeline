import pandas as pd
from typing import Dict, Any
from app.agents.base import call_ai
from app.config import MAX_SAMPLE_ROWS
from app.audit import log_event


SYSTEM_PROMPT = """You are a CRM data classification expert. Your job is to analyze CSV data and determine
which Salesforce object it maps to: Account, Contact, Lead, or Opportunity.

Analyze the column names and sample data to make your determination.

Respond in JSON format:
{
  "classification": "Account|Contact|Lead|Opportunity|Unified",
  "confidence": 0.0-1.0,
  "reasoning": "explanation",
  "detected_entities": ["list of SF objects found in data"],
  "column_mapping_hints": {"source_col": "likely_sf_field"}
}

If the file contains data for multiple Salesforce objects (company + contact + deal info),
classify it as "Unified".
"""


def classify_with_ai(filename: str, columns: list, sample_data: list) -> Dict[str, Any]:
    user_prompt = f"""Filename: {filename}
Columns: {columns}
Sample Data (first {MAX_SAMPLE_ROWS} rows):
{sample_data}

Classify this file."""

    try:
        result = call_ai(SYSTEM_PROMPT, user_prompt, expect_json=True)
        log_event("classification_agent", "ai_classification", {
            "file": filename,
            "result": result.get("classification"),
            "confidence": result.get("confidence"),
        })
        return result
    except Exception as e:
        log_event("classification_agent", "ai_classification_failed", {
            "file": filename, "error": str(e)
        }, status="error")
        return {
            "classification": "Unknown",
            "confidence": 0.0,
            "reasoning": f"AI classification failed: {e}",
            "detected_entities": [],
            "column_mapping_hints": {},
        }
