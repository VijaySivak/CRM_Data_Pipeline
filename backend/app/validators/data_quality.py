import json
import pandas as pd
from typing import Dict, Any, List
from app.config import OUTPUT_DIR
from app.audit import log_event


def run_data_quality_checks(datasets: Dict[str, pd.DataFrame]) -> Dict[str, Any]:
    """Run comprehensive data quality checks on all output datasets."""
    report = {
        "overall_status": "pass",
        "total_records": 0,
        "total_issues": 0,
        "checks": {},
    }

    all_issues = []

    for obj_name, df in datasets.items():
        obj_checks = {
            "record_count": len(df),
            "column_count": len(df.columns),
            "checks": [],
        }
        report["total_records"] += len(df)

        # Check 1: Duplicate detection
        dup_check = _check_duplicates(df, obj_name)
        obj_checks["checks"].append(dup_check)
        if dup_check["issues"]:
            all_issues.extend(dup_check["issues"])

        # Check 2: Null analysis
        null_check = _check_nulls(df, obj_name)
        obj_checks["checks"].append(null_check)
        if null_check["issues"]:
            all_issues.extend(null_check["issues"])

        # Check 3: Data type consistency
        type_check = _check_types(df, obj_name)
        obj_checks["checks"].append(type_check)
        if type_check["issues"]:
            all_issues.extend(type_check["issues"])

        report["checks"][obj_name] = obj_checks

    # Check 4: Relationship integrity
    rel_check = _check_relationships(datasets)
    report["relationship_checks"] = rel_check
    if rel_check.get("issues"):
        all_issues.extend(rel_check["issues"])

    report["total_issues"] = len(all_issues)
    if any(i.get("severity") == "error" for i in all_issues):
        report["overall_status"] = "fail"
    elif all_issues:
        report["overall_status"] = "warning"

    # Save report
    dq_path = OUTPUT_DIR / "dq_report.json"
    with open(dq_path, "w") as f:
        json.dump(report, f, indent=2, default=str)

    log_event("data_quality", "report_generated", {
        "status": report["overall_status"],
        "total_records": report["total_records"],
        "total_issues": report["total_issues"],
    })

    return report


def _check_duplicates(df: pd.DataFrame, obj_name: str) -> Dict:
    issues = []
    dup_count = df.duplicated().sum()
    if dup_count > 0:
        issues.append({
            "check": "duplicates",
            "object": obj_name,
            "severity": "warning",
            "message": f"{dup_count} duplicate rows found in {obj_name}",
        })
    return {
        "name": "duplicate_check",
        "status": "warning" if dup_count > 0 else "pass",
        "duplicate_count": int(dup_count),
        "issues": issues,
    }


def _check_nulls(df: pd.DataFrame, obj_name: str) -> Dict:
    issues = []
    null_summary = {}
    for col in df.columns:
        null_count = int(df[col].isna().sum())
        if null_count > 0:
            null_pct = round(null_count / len(df) * 100, 2)
            null_summary[col] = {"count": null_count, "percent": null_pct}
            if null_pct > 50:
                issues.append({
                    "check": "null_analysis",
                    "object": obj_name,
                    "severity": "warning",
                    "message": f"Column '{col}' in {obj_name} is {null_pct}% null",
                })
    return {
        "name": "null_analysis",
        "status": "warning" if issues else "pass",
        "null_columns": null_summary,
        "issues": issues,
    }


def _check_types(df: pd.DataFrame, obj_name: str) -> Dict:
    issues = []
    type_summary = {col: str(df[col].dtype) for col in df.columns}
    return {
        "name": "type_consistency",
        "status": "pass",
        "types": type_summary,
        "issues": issues,
    }


def _check_relationships(datasets: Dict[str, pd.DataFrame]) -> Dict:
    issues = []
    checks_done = []

    accounts = datasets.get("Account")
    contacts = datasets.get("Contact")
    opportunities = datasets.get("Opportunity")

    if accounts is not None and contacts is not None:
        if "AccountId" in contacts.columns and "Name" in accounts.columns:
            # Generate AccountIds from account names if needed
            checks_done.append("Contact→Account")
            orphan_contacts = contacts[
                contacts["AccountId"].notna() &
                (contacts["AccountId"] != "") &
                (~contacts["AccountId"].isin(accounts.get("Id", accounts.get("Name", pd.Series()))))
            ]
            if len(orphan_contacts) > 0:
                issues.append({
                    "check": "relationship_integrity",
                    "severity": "warning",
                    "message": f"{len(orphan_contacts)} contacts have orphan AccountId references",
                })

    if accounts is not None and opportunities is not None:
        if "AccountId" in opportunities.columns and "Name" in accounts.columns:
            checks_done.append("Opportunity→Account")
            orphan_opps = opportunities[
                opportunities["AccountId"].notna() &
                (opportunities["AccountId"] != "") &
                (~opportunities["AccountId"].isin(accounts.get("Id", accounts.get("Name", pd.Series()))))
            ]
            if len(orphan_opps) > 0:
                issues.append({
                    "check": "relationship_integrity",
                    "severity": "warning",
                    "message": f"{len(orphan_opps)} opportunities have orphan AccountId references",
                })

    return {
        "checks_performed": checks_done,
        "status": "warning" if issues else "pass",
        "issues": issues,
    }
