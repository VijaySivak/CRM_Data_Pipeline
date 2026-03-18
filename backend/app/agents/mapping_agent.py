import json
from typing import Dict, Any, List
from app.agents.base import call_ai
from app.config import SALESFORCE_SCHEMAS, OUTPUT_DIR, MAX_SAMPLE_ROWS
from app.audit import log_event


SYSTEM_PROMPT = """You are a Salesforce schema mapping expert. Given source CRM columns and sample data,
generate a mapping specification to transform the data into Salesforce-compatible schema.

For each target Salesforce object, provide:
1. Column mappings (source → target)
2. Transformation hints (e.g., "split full name into FirstName/LastName")
3. Default values for required fields that have no source mapping

Target Salesforce schemas:
- Account: Name (required), Industry, Phone, Website, BillingStreet, BillingCity, BillingState, BillingPostalCode, BillingCountry, AnnualRevenue, NumberOfEmployees, Description, Type
- Contact: LastName (required), FirstName, Email, Phone, Title, Department, MailingStreet, MailingCity, MailingState, MailingPostalCode, MailingCountry, AccountId
- Lead: LastName (required), Company (required), FirstName, Email, Phone, Title, Status, LeadSource, Industry
- Opportunity: Name (required), StageName (required), CloseDate (required), Amount, Probability, Type, LeadSource, Description, AccountId

Respond in JSON format:
{
  "mappings": {
    "<SalesforceObject>": {
      "field_mappings": {
        "<sf_field>": {
          "source_column": "<src_col or null>",
          "transformation": "<description or null>",
          "default_value": "<value or null>"
        }
      }
    }
  },
  "explanation": "overall reasoning",
  "confidence": 0.0-1.0
}
"""


def generate_mapping(
    classification: Dict[str, Any],
    profiles: Dict[str, Any],
    file_data_samples: Dict[str, List[Dict]],
) -> Dict[str, Any]:
    user_prompt_parts = ["Source data analysis:\n"]

    for fname, cls in classification.items():
        sf_obj = cls.get("classification", "Unknown")
        user_prompt_parts.append(f"File: {fname}")
        user_prompt_parts.append(f"  Classified as: {sf_obj}")

        if fname in profiles:
            cols = list(profiles[fname].get("columns", {}).keys())
            user_prompt_parts.append(f"  Columns: {cols}")

        if fname in file_data_samples:
            sample = file_data_samples[fname][:5]
            user_prompt_parts.append(f"  Sample rows: {json.dumps(sample, default=str)}")

        user_prompt_parts.append("")

    user_prompt = "\n".join(user_prompt_parts)
    user_prompt += "\nGenerate the complete mapping specification."

    try:
        result = call_ai(SYSTEM_PROMPT, user_prompt, expect_json=True)
        log_event("mapping_agent", "mapping_generated", {
            "confidence": result.get("confidence"),
            "objects_mapped": list(result.get("mappings", {}).keys()),
        })

        # Save mapping spec
        spec_path = OUTPUT_DIR / "mapping_spec.json"
        with open(spec_path, "w") as f:
            json.dump(result, f, indent=2)

        return result

    except Exception as e:
        log_event("mapping_agent", "mapping_failed", {"error": str(e)}, status="error")
        return _fallback_mapping(classification, profiles)


def _fallback_mapping(classification: Dict, profiles: Dict) -> Dict:
    """Rule-based fallback mapping when AI fails."""
    log_event("mapping_agent", "using_fallback_mapping")

    mappings = {}

    common_mappings = {
        "Account": {
            "Name": ["company_name", "company", "account_name", "organization", "firm_name"],
            "Industry": ["industry", "sector", "vertical"],
            "Phone": ["company_phone", "phone", "business_phone"],
            "Website": ["website", "url", "web"],
            "AnnualRevenue": ["annual_revenue", "revenue"],
            "NumberOfEmployees": ["num_employees", "employees", "employee_count", "headcount"],
            "BillingCity": ["city", "billing_city"],
            "BillingState": ["state", "billing_state"],
            "BillingCountry": ["country", "billing_country"],
        },
        "Contact": {
            "FirstName": ["first_name", "firstname", "fname"],
            "LastName": ["last_name", "lastname", "lname", "surname"],
            "Email": ["email", "contact_email", "email_address"],
            "Phone": ["phone", "contact_phone", "mobile"],
            "Title": ["title", "job_title", "position"],
            "Department": ["department", "dept"],
        },
        "Lead": {
            "FirstName": ["first_name", "firstname"],
            "LastName": ["last_name", "lastname", "lead_name"],
            "Company": ["company", "company_name", "organization"],
            "Email": ["email", "lead_email"],
            "Phone": ["phone", "lead_phone"],
            "Status": ["status", "lead_status"],
            "LeadSource": ["source", "lead_source"],
        },
        "Opportunity": {
            "Name": ["deal_name", "opportunity_name", "deal", "name"],
            "Amount": ["amount", "deal_value", "value", "revenue"],
            "StageName": ["stage", "deal_stage", "status", "pipeline_stage"],
            "CloseDate": ["close_date", "expected_close", "closing_date"],
            "Probability": ["probability", "win_probability", "likelihood"],
        },
    }

    for fname, cls in classification.items():
        sf_obj = cls.get("classification", "Unknown")
        if sf_obj == "Unified":
            continue
        if sf_obj not in common_mappings:
            continue

        src_cols = cls.get("columns", [])
        if not src_cols and fname in profiles:
            src_cols = list(profiles[fname].get("columns", {}).keys())

        field_mappings = {}
        for sf_field, source_hints in common_mappings[sf_obj].items():
            matched = None
            for hint in source_hints:
                for src in src_cols:
                    if hint == src.lower() or hint in src.lower():
                        matched = src
                        break
                if matched:
                    break

            field_mappings[sf_field] = {
                "source_column": matched,
                "transformation": None,
                "default_value": None,
            }

        mappings[sf_obj] = {"field_mappings": field_mappings}

    result = {
        "mappings": mappings,
        "explanation": "Fallback rule-based mapping (AI unavailable)",
        "confidence": 0.5,
    }

    spec_path = OUTPUT_DIR / "mapping_spec.json"
    with open(spec_path, "w") as f:
        json.dump(result, f, indent=2)

    return result
