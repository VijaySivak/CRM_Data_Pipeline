import json
import pandas as pd
import numpy as np
import time
from pathlib import Path
from typing import Dict, Any, List, Optional
from app.config import OUTPUT_DIR, UPLOAD_DIR, SALESFORCE_SCHEMAS
from app.sandbox import TransformationSandbox
from app.audit import log_event
from app.validators.data_quality import run_data_quality_checks
from app.validators.verification import generate_verification_report


class ETLExecutor:
    """Orchestrates the full ETL execution pipeline."""

    def __init__(self):
        self.source_data: Dict[str, pd.DataFrame] = {}
        self.output_data: Dict[str, pd.DataFrame] = {}
        self.exceptions: List[Dict] = []
        self.execution_log: List[Dict] = []

    def load_source_data(self, file_paths: Dict[str, Path]):
        for fname, fpath in file_paths.items():
            self.source_data[fname] = pd.read_csv(fpath)
            log_event("etl", "source_loaded", {"file": fname, "rows": len(self.source_data[fname])})

    def execute_unified(self, df: pd.DataFrame, mapping_spec: Dict, code: str) -> Dict[str, Any]:
        """Handle unified file: split into multiple SF objects then transform."""
        start = time.time()
        log_event("etl", "unified_execution_start", {"rows": len(df)})

        sandbox = TransformationSandbox(code)
        prep_result = sandbox.prepare()

        if not prep_result.safe:
            log_event("etl", "code_unsafe", {"issues": prep_result.issues}, status="error")
            return self._fallback_unified(df, mapping_spec)

        results = {}
        for sf_obj in ["Account", "Contact", "Opportunity"]:
            func_name = f"transform_{sf_obj.lower()}"
            if func_name in sandbox.functions:
                exec_result = sandbox.execute(func_name, df)
                if exec_result["success"]:
                    result_df = exec_result["data"]
                    result_df = self._deduplicate(result_df, sf_obj)
                    self.output_data[sf_obj] = result_df
                    results[sf_obj] = {
                        "success": True,
                        "rows": len(result_df),
                        "columns": list(result_df.columns),
                    }
                else:
                    self.exceptions.append({
                        "object": sf_obj,
                        "error": exec_result["error"],
                        "type": "transformation_error",
                    })
                    results[sf_obj] = {"success": False, "error": exec_result["error"]}
                    # Fallback for this object
                    fallback_df = self._fallback_transform(df, sf_obj, mapping_spec)
                    if fallback_df is not None:
                        self.output_data[sf_obj] = fallback_df
                        results[sf_obj]["fallback"] = True
                        results[sf_obj]["rows"] = len(fallback_df)

        elapsed = round(time.time() - start, 3)
        log_event("etl", "unified_execution_complete", {"elapsed_seconds": elapsed, "results": results})
        return {"results": results, "elapsed_seconds": elapsed}

    def execute_multi(self, file_paths: Dict[str, Path], classification: Dict,
                      mapping_spec: Dict, code: str) -> Dict[str, Any]:
        """Handle multi-file upload: transform each file to its SF object."""
        start = time.time()
        log_event("etl", "multi_execution_start", {"files": len(file_paths)})

        sandbox = TransformationSandbox(code)
        prep_result = sandbox.prepare()

        if not prep_result.safe:
            log_event("etl", "code_unsafe", {"issues": prep_result.issues}, status="error")
            return self._fallback_multi(file_paths, classification, mapping_spec)

        results = {}
        for fname, fpath in file_paths.items():
            df = pd.read_csv(fpath)
            cls = classification.get(fname, {})
            sf_obj = cls.get("classification", "Unknown")

            if sf_obj == "Unknown":
                self.exceptions.append({
                    "file": fname,
                    "error": "Unknown classification",
                    "type": "classification_error",
                })
                results[fname] = {"success": False, "error": "Unknown classification"}
                continue

            func_name = f"transform_{sf_obj.lower()}"
            if func_name in sandbox.functions:
                exec_result = sandbox.execute(func_name, df)
                if exec_result["success"]:
                    result_df = exec_result["data"]
                    result_df = self._deduplicate(result_df, sf_obj)
                    self.output_data[sf_obj] = result_df
                    results[fname] = {
                        "success": True,
                        "sf_object": sf_obj,
                        "rows": len(result_df),
                        "columns": list(result_df.columns),
                    }
                else:
                    self.exceptions.append({
                        "file": fname,
                        "object": sf_obj,
                        "error": exec_result["error"],
                        "type": "transformation_error",
                    })
                    fallback_df = self._fallback_transform(df, sf_obj, mapping_spec)
                    if fallback_df is not None:
                        self.output_data[sf_obj] = fallback_df
                        results[fname] = {
                            "success": True,
                            "sf_object": sf_obj,
                            "rows": len(fallback_df),
                            "fallback": True,
                        }
                    else:
                        results[fname] = {"success": False, "error": exec_result["error"]}
            else:
                self.exceptions.append({
                    "file": fname,
                    "object": sf_obj,
                    "error": f"No transform function: {func_name}",
                    "type": "missing_function",
                })
                fallback_df = self._fallback_transform(df, sf_obj, mapping_spec)
                if fallback_df is not None:
                    self.output_data[sf_obj] = fallback_df
                    results[fname] = {
                        "success": True,
                        "sf_object": sf_obj,
                        "rows": len(fallback_df),
                        "fallback": True,
                    }

        elapsed = round(time.time() - start, 3)
        log_event("etl", "multi_execution_complete", {"elapsed_seconds": elapsed})
        return {"results": results, "elapsed_seconds": elapsed}

    def save_outputs(self) -> Dict[str, str]:
        """Save all output DataFrames as CSVs."""
        saved = {}
        for sf_obj, df in self.output_data.items():
            filename = f"sf_{sf_obj.lower()}s.csv"
            path = OUTPUT_DIR / filename
            df.to_csv(path, index=False)
            saved[sf_obj] = str(path)
            log_event("etl", "output_saved", {"object": sf_obj, "path": filename, "rows": len(df)})

        # Save exceptions
        if self.exceptions:
            exc_df = pd.DataFrame(self.exceptions)
            exc_path = OUTPUT_DIR / "exceptions.csv"
            exc_df.to_csv(exc_path, index=False)
            saved["exceptions"] = str(exc_path)

        return saved

    def run_validation(self, source_profiles: Dict, classification: Dict) -> Dict[str, Any]:
        """Run DQ checks and verification."""
        dq_report = run_data_quality_checks(self.output_data)
        ver_report = generate_verification_report(self.output_data, source_profiles, classification)
        return {
            "data_quality": dq_report,
            "verification": ver_report,
        }

    def _deduplicate(self, df: pd.DataFrame, sf_obj: str) -> pd.DataFrame:
        before = len(df)
        df = df.drop_duplicates()
        after = len(df)
        if before != after:
            log_event("etl", "deduplication", {
                "object": sf_obj, "before": before, "after": after,
                "removed": before - after,
            })
        return df.reset_index(drop=True)

    def _fallback_transform(self, df: pd.DataFrame, sf_obj: str,
                             mapping_spec: Dict) -> Optional[pd.DataFrame]:
        """Rule-based fallback transformation."""
        log_event("etl", "fallback_transform", {"object": sf_obj})
        try:
            mappings = mapping_spec.get("mappings", {}).get(sf_obj, {})
            field_maps = mappings.get("field_mappings", {})

            result = pd.DataFrame()
            for sf_field, mapping in field_maps.items():
                src = mapping.get("source_column")
                default = mapping.get("default_value")

                if src and src in df.columns:
                    result[sf_field] = df[src].fillna(default or "").astype(str).str.strip()
                elif default:
                    result[sf_field] = default

            if result.empty:
                return None

            return result

        except Exception as e:
            log_event("etl", "fallback_failed", {"object": sf_obj, "error": str(e)}, status="error")
            return None

    def _fallback_unified(self, df: pd.DataFrame, mapping_spec: Dict) -> Dict[str, Any]:
        """Fallback for unified file processing."""
        results = {}
        for sf_obj in ["Account", "Contact", "Opportunity"]:
            fallback_df = self._fallback_transform(df, sf_obj, mapping_spec)
            if fallback_df is not None:
                self.output_data[sf_obj] = fallback_df
                results[sf_obj] = {"success": True, "rows": len(fallback_df), "fallback": True}
        return {"results": results, "fallback": True}

    def _fallback_multi(self, file_paths: Dict[str, Path], classification: Dict,
                         mapping_spec: Dict) -> Dict[str, Any]:
        """Fallback for multi-file processing."""
        results = {}
        for fname, fpath in file_paths.items():
            df = pd.read_csv(fpath)
            sf_obj = classification.get(fname, {}).get("classification", "Unknown")
            if sf_obj != "Unknown":
                fallback_df = self._fallback_transform(df, sf_obj, mapping_spec)
                if fallback_df is not None:
                    self.output_data[sf_obj] = fallback_df
                    results[fname] = {"success": True, "sf_object": sf_obj, "rows": len(fallback_df), "fallback": True}
        return {"results": results, "fallback": True}
