import json
import re
import pandas as pd
from pathlib import Path
from typing import Dict, List, Optional
from app.config import OUTPUT_DIR, MAX_SAMPLE_ROWS
from app.audit import log_event


FILENAME_HINTS = {
    "account": "Account",
    "company": "Account",
    "contact": "Contact",
    "people": "Contact",
    "person": "Contact",
    "lead": "Lead",
    "prospect": "Lead",
    "opportunity": "Opportunity",
    "deal": "Opportunity",
    "pipeline": "Opportunity",
}

COLUMN_HINTS = {
    "Account": ["company_name", "company", "account_name", "organization", "firm",
                 "industry", "annual_revenue", "num_employees", "website", "billing"],
    "Contact": ["email", "contact_email", "first_name", "last_name", "contact_name",
                 "phone", "title", "department", "mailing"],
    "Lead": ["lead_source", "lead_status", "prospect", "lead_name", "lead_company"],
    "Opportunity": ["deal_value", "deal_name", "amount", "stage", "close_date",
                     "probability", "opportunity_name", "deal_stage", "revenue"],
}


def classify_by_filename(filename: str) -> Optional[str]:
    name_lower = filename.lower().replace(".csv", "").replace("_", " ").replace("-", " ")
    for hint, sf_object in FILENAME_HINTS.items():
        if hint in name_lower:
            return sf_object
    return None


def classify_by_columns(columns: List[str]) -> Dict[str, float]:
    scores = {}
    cols_lower = [c.lower() for c in columns]
    for sf_object, hints in COLUMN_HINTS.items():
        match_count = sum(1 for h in hints if any(h in c for c in cols_lower))
        if match_count > 0:
            scores[sf_object] = match_count / len(hints)
    return scores


def classify_by_data_sampling(df: pd.DataFrame) -> Dict[str, float]:
    sample = df.head(MAX_SAMPLE_ROWS)
    scores = {}

    for col in sample.columns:
        col_data = sample[col].dropna().astype(str)
        if col_data.empty:
            continue

        email_pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
        email_matches = col_data.str.contains(email_pattern, regex=True).sum()
        if email_matches > len(col_data) * 0.3:
            scores["Contact"] = scores.get("Contact", 0) + 0.4

        phone_pattern = r'[\+]?[\d\s\-\(\)]{7,}'
        phone_matches = col_data.str.contains(phone_pattern, regex=True).sum()
        if phone_matches > len(col_data) * 0.3:
            scores["Contact"] = scores.get("Contact", 0) + 0.2

        currency_pattern = r'[\$€£]?\d+[\d,]*\.?\d*'
        try:
            numeric_vals = pd.to_numeric(col_data.str.replace(r'[\$,€£]', '', regex=True), errors='coerce')
            if numeric_vals.notna().sum() > len(col_data) * 0.5:
                if numeric_vals.median() > 100:
                    scores["Opportunity"] = scores.get("Opportunity", 0) + 0.3
                    scores["Account"] = scores.get("Account", 0) + 0.1
        except Exception:
            pass

        date_count = pd.to_datetime(col_data, errors='coerce', infer_datetime_format=True).notna().sum()
        if date_count > len(col_data) * 0.5:
            scores["Opportunity"] = scores.get("Opportunity", 0) + 0.2

    return scores


def is_unified_file(df: pd.DataFrame) -> bool:
    cols_lower = [c.lower() for c in df.columns]
    has_company = any(k in c for c in cols_lower for k in ["company", "account", "organization"])
    has_contact = any(k in c for c in cols_lower for k in ["email", "contact", "first_name", "last_name"])
    has_deal = any(k in c for c in cols_lower for k in ["deal", "amount", "stage", "opportunity", "revenue"])
    return has_company and has_contact and has_deal


def classify_files(file_paths: Dict[str, Path]) -> Dict:
    results = {}

    if len(file_paths) == 1:
        fname, fpath = list(file_paths.items())[0]
        df = pd.read_csv(fpath)
        if is_unified_file(df):
            results[fname] = {
                "classification": "Unified",
                "confidence": 0.95,
                "method": "unified_detection",
                "contains": ["Account", "Contact", "Opportunity"],
                "columns": list(df.columns),
                "row_count": len(df),
            }
            log_event("classification", "unified_file_detected", {"file": fname})
            _save_classification(results)
            return results

    for fname, fpath in file_paths.items():
        df = pd.read_csv(fpath)
        columns = list(df.columns)

        # Step 1: Filename heuristic
        fn_class = classify_by_filename(fname)

        # Step 2: Column header detection
        col_scores = classify_by_columns(columns)

        # Step 3: Data sampling
        data_scores = classify_by_data_sampling(df)

        # Combine scores
        combined = {}
        if fn_class:
            combined[fn_class] = combined.get(fn_class, 0) + 0.5

        for obj, score in col_scores.items():
            combined[obj] = combined.get(obj, 0) + score * 0.3

        for obj, score in data_scores.items():
            combined[obj] = combined.get(obj, 0) + score * 0.2

        if combined:
            best = max(combined, key=combined.get)
            confidence = min(combined[best], 1.0)
        else:
            best = "Unknown"
            confidence = 0.0

        method_parts = []
        if fn_class:
            method_parts.append("filename")
        if col_scores:
            method_parts.append("columns")
        if data_scores:
            method_parts.append("data_sampling")

        results[fname] = {
            "classification": best,
            "confidence": round(confidence, 3),
            "method": "+".join(method_parts) if method_parts else "none",
            "all_scores": {k: round(v, 3) for k, v in combined.items()},
            "columns": columns,
            "row_count": len(df),
        }

        log_event("classification", "file_classified", {
            "file": fname, "result": best, "confidence": round(confidence, 3)
        })

    _save_classification(results)
    return results


def _save_classification(results: Dict):
    out_path = OUTPUT_DIR / "file_classification.json"
    with open(out_path, "w") as f:
        json.dump(results, f, indent=2)
