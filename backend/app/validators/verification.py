import json
import pandas as pd
from typing import Dict, Any
from app.config import OUTPUT_DIR, SALESFORCE_SCHEMAS, VALID_STAGES
from app.validators.schema_validator import validate_schema
from app.audit import log_event


def generate_verification_report(
    datasets: Dict[str, pd.DataFrame],
    source_profiles: Dict[str, Any],
    classification: Dict[str, Any],
) -> Dict[str, Any]:
    """Generate comprehensive verification report."""
    report = {
        "status": "pass",
        "summary": {},
        "schema_validations": {},
        "record_counts": {},
        "field_coverage": {},
        "issues": [],
    }

    total_source_rows = sum(
        p.get("row_count", 0) for p in source_profiles.values()
    )
    total_output_rows = sum(len(df) for df in datasets.values())

    report["summary"] = {
        "source_files": len(source_profiles),
        "source_total_rows": total_source_rows,
        "output_objects": len(datasets),
        "output_total_rows": total_output_rows,
    }

    # Schema validation for each output
    for obj_name, df in datasets.items():
        validation = validate_schema(df, obj_name)
        report["schema_validations"][obj_name] = validation

        report["record_counts"][obj_name] = {
            "count": len(df),
            "columns": list(df.columns),
        }

        # Field coverage
        schema = SALESFORCE_SCHEMAS.get(obj_name, {})
        all_fields = set(schema.get("required", []) + schema.get("optional", []))
        covered = set(df.columns) & all_fields
        report["field_coverage"][obj_name] = {
            "total_sf_fields": len(all_fields),
            "covered": len(covered),
            "coverage_pct": round(len(covered) / len(all_fields) * 100, 1) if all_fields else 0,
            "missing": list(all_fields - covered),
        }

        if not validation["valid"]:
            report["status"] = "fail"
            for err in validation["errors"]:
                report["issues"].append({
                    "object": obj_name,
                    "severity": "error",
                    "message": err,
                })

        for warn in validation.get("warnings", []):
            report["issues"].append({
                "object": obj_name,
                "severity": "warning",
                "message": warn,
            })

    # Deduplication check
    for obj_name, df in datasets.items():
        dup_count = df.duplicated().sum()
        if dup_count > 0:
            report["issues"].append({
                "object": obj_name,
                "severity": "warning",
                "message": f"{dup_count} duplicate records found",
            })

    if report["status"] != "fail" and report["issues"]:
        report["status"] = "warning"

    # Save report
    ver_path = OUTPUT_DIR / "verification_report.json"
    with open(ver_path, "w") as f:
        json.dump(report, f, indent=2, default=str)

    log_event("verification", "report_generated", {
        "status": report["status"],
        "issues": len(report["issues"]),
    })

    return report
