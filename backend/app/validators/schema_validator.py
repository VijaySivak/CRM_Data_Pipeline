import pandas as pd
from typing import Dict, Any, List
from app.config import SALESFORCE_SCHEMAS, VALID_STAGES, LEAD_STATUSES


def validate_schema(df: pd.DataFrame, sf_object: str) -> Dict[str, Any]:
    """Validate a DataFrame against a Salesforce object schema."""
    schema = SALESFORCE_SCHEMAS.get(sf_object)
    if not schema:
        return {"valid": False, "errors": [f"Unknown Salesforce object: {sf_object}"]}

    errors = []
    warnings = []
    columns = set(df.columns)
    required = schema["required"]
    optional = schema["optional"]
    valid_fields = set(required + optional)

    # Check required fields
    for field in required:
        if field not in columns:
            errors.append(f"Missing required field: {field}")
        else:
            null_count = df[field].isna().sum()
            if null_count > 0:
                errors.append(f"Required field '{field}' has {null_count} null values")

    # Check for unknown fields
    for col in columns:
        if col not in valid_fields and col != "Id" and col != "AccountId":
            warnings.append(f"Unknown field: {col}")

    # Object-specific validations
    if sf_object == "Opportunity":
        if "StageName" in columns:
            invalid_stages = df[~df["StageName"].isin(VALID_STAGES)]["StageName"].unique()
            if len(invalid_stages) > 0:
                errors.append(f"Invalid stages found: {list(invalid_stages)[:5]}")

        if "CloseDate" in columns:
            bad_dates = pd.to_datetime(df["CloseDate"], errors="coerce").isna().sum()
            if bad_dates > 0:
                warnings.append(f"{bad_dates} rows have unparseable CloseDate values")

        if "Amount" in columns:
            neg_amounts = (pd.to_numeric(df["Amount"], errors="coerce") < 0).sum()
            if neg_amounts > 0:
                warnings.append(f"{neg_amounts} rows have negative Amount values")

    if sf_object == "Lead":
        if "Status" in columns:
            invalid_status = df[~df["Status"].isin(LEAD_STATUSES)]["Status"].unique()
            if len(invalid_status) > 0:
                warnings.append(f"Non-standard lead statuses: {list(invalid_status)[:5]}")

    if sf_object == "Contact":
        if "Email" in columns:
            import re
            email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
            invalid_emails = df[
                df["Email"].notna() &
                ~df["Email"].str.match(email_pattern, na=False)
            ]["Email"].nunique()
            if invalid_emails > 0:
                warnings.append(f"{invalid_emails} unique invalid email formats")

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "field_count": len(columns),
        "row_count": len(df),
    }
