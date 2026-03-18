import json
import shutil
import pandas as pd
from pathlib import Path
from typing import Dict, Any, List, Optional
from fastapi import FastAPI, UploadFile, File, HTTPException, Body
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

from app.config import UPLOAD_DIR, OUTPUT_DIR, SALESFORCE_OBJECTS, MAX_SAMPLE_ROWS
from app.audit import log_event, get_audit_log, clear_audit_log
from app.classifier import classify_files
from app.profiler import profile_all_files, profile_dataframe
from app.agents.mapping_agent import generate_mapping
from app.agents.transformation_agent import generate_transformation_code
from app.guardrails import validate_code
from app.etl_executor import ETLExecutor

app = FastAPI(title="CRM ETL Pipeline", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory pipeline state
pipeline_state: Dict[str, Any] = {
    "files": {},
    "classification": None,
    "profiles": None,
    "mapping_spec": None,
    "transformation_code": None,
    "execution_result": None,
    "validation_result": None,
    "exceptions": [],
}


def _get_file_paths() -> Dict[str, Path]:
    return {fname: UPLOAD_DIR / fname for fname, info in pipeline_state["files"].items()}


def _get_sample_data(file_paths: Dict[str, Path], max_rows: int = MAX_SAMPLE_ROWS) -> Dict[str, List[Dict]]:
    samples = {}
    for fname, fpath in file_paths.items():
        df = pd.read_csv(fpath)
        samples[fname] = df.head(max_rows).to_dict(orient="records")
    return samples


# ─── UPLOAD ────────────────────────────────────────────────
@app.post("/upload")
async def upload_files(files: List[UploadFile] = File(...)):
    """Upload one or more CSV files."""
    # Clear previous state
    for f in UPLOAD_DIR.glob("*.csv"):
        f.unlink()
    pipeline_state.update({
        "files": {},
        "classification": None,
        "profiles": None,
        "mapping_spec": None,
        "transformation_code": None,
        "execution_result": None,
        "validation_result": None,
        "exceptions": [],
    })
    clear_audit_log()

    uploaded = []
    for file in files:
        if not file.filename.endswith(".csv"):
            raise HTTPException(400, f"Only CSV files are supported: {file.filename}")

        dest = UPLOAD_DIR / file.filename
        content = await file.read()
        with open(dest, "wb") as f:
            f.write(content)

        df = pd.read_csv(dest)
        pipeline_state["files"][file.filename] = {
            "path": str(dest),
            "rows": len(df),
            "columns": list(df.columns),
        }
        uploaded.append({
            "filename": file.filename,
            "rows": len(df),
            "columns": list(df.columns),
        })

        log_event("upload", "file_uploaded", {
            "filename": file.filename, "rows": len(df), "columns": len(df.columns),
        })

    return {"status": "success", "files": uploaded, "count": len(uploaded)}


# ─── CLASSIFY ──────────────────────────────────────────────
@app.get("/classify")
async def classify():
    """Classify uploaded files into Salesforce object types."""
    if not pipeline_state["files"]:
        raise HTTPException(400, "No files uploaded. Use /upload first.")

    file_paths = _get_file_paths()
    result = classify_files(file_paths)
    pipeline_state["classification"] = result

    return {"status": "success", "classification": result}


# ─── PROFILE ───────────────────────────────────────────────
@app.get("/profile")
async def profile():
    """Profile uploaded data files."""
    if not pipeline_state["files"]:
        raise HTTPException(400, "No files uploaded. Use /upload first.")

    file_paths = _get_file_paths()
    result = profile_all_files(file_paths)
    pipeline_state["profiles"] = result

    return {"status": "success", "profiles": result}


# ─── MAP ───────────────────────────────────────────────────
@app.post("/map")
async def generate_map():
    """Generate AI-driven schema mapping."""
    if not pipeline_state["classification"]:
        raise HTTPException(400, "Files not classified. Use /classify first.")
    if not pipeline_state["profiles"]:
        raise HTTPException(400, "Files not profiled. Use /profile first.")

    file_paths = _get_file_paths()
    sample_data = _get_sample_data(file_paths)

    result = generate_mapping(
        classification=pipeline_state["classification"],
        profiles=pipeline_state["profiles"],
        file_data_samples=sample_data,
    )
    pipeline_state["mapping_spec"] = result

    return {"status": "success", "mapping": result}


# ─── GENERATE CODE ─────────────────────────────────────────
@app.post("/generate-code")
async def generate_code():
    """Generate AI-driven transformation code."""
    if not pipeline_state["mapping_spec"]:
        raise HTTPException(400, "Mapping not generated. Use /map first.")

    file_paths = _get_file_paths()
    sample_data = _get_sample_data(file_paths)

    result = generate_transformation_code(
        mapping_spec=pipeline_state["mapping_spec"],
        profiles=pipeline_state["profiles"],
        classification=pipeline_state["classification"],
        sample_data=sample_data,
    )

    # Validate the generated code
    code = result.get("code", "")
    guardrail_result = validate_code(code)

    result["guardrail_check"] = guardrail_result.to_dict()
    pipeline_state["transformation_code"] = result

    return {
        "status": "success",
        "code": code,
        "explanation": result.get("explanation"),
        "confidence": result.get("confidence"),
        "safe": guardrail_result.safe,
        "guardrail_issues": guardrail_result.issues,
        "functions": result.get("functions", []),
    }


# ─── TRANSFORM ─────────────────────────────────────────────
@app.post("/transform")
async def transform():
    """Execute ETL transformation."""
    if not pipeline_state["transformation_code"]:
        raise HTTPException(400, "Code not generated. Use /generate-code first.")

    code = pipeline_state["transformation_code"].get("code", "")
    if not code:
        raise HTTPException(400, "No transformation code available.")

    file_paths = _get_file_paths()
    classification = pipeline_state["classification"]
    mapping_spec = pipeline_state["mapping_spec"]

    executor = ETLExecutor()

    # Check if unified or multi-file
    is_unified = any(
        cls.get("classification") == "Unified"
        for cls in classification.values()
    )

    if is_unified:
        fname = list(file_paths.keys())[0]
        df = pd.read_csv(file_paths[fname])
        exec_result = executor.execute_unified(df, mapping_spec, code)
    else:
        exec_result = executor.execute_multi(file_paths, classification, mapping_spec, code)

    # Save outputs
    saved = executor.save_outputs()
    exec_result["saved_files"] = saved

    # Run validation
    validation = executor.run_validation(pipeline_state["profiles"], classification)
    exec_result["validation"] = validation

    pipeline_state["execution_result"] = exec_result
    pipeline_state["exceptions"] = executor.exceptions
    pipeline_state["validation_result"] = validation

    # Build output summary
    output_summary = {}
    for sf_obj, df in executor.output_data.items():
        output_summary[sf_obj] = {
            "rows": len(df),
            "columns": list(df.columns),
            "preview": df.head(5).to_dict(orient="records"),
        }

    return {
        "status": "success",
        "execution": exec_result,
        "outputs": output_summary,
        "exceptions": executor.exceptions,
    }


# ─── RESULTS ───────────────────────────────────────────────
@app.get("/results")
async def get_results():
    """Get all output artifacts and summaries."""
    outputs = {}
    for f in OUTPUT_DIR.iterdir():
        if f.suffix in (".csv", ".json", ".jsonl", ".py"):
            outputs[f.name] = {
                "path": str(f),
                "size_bytes": f.stat().st_size,
            }

    # Build data previews
    previews = {}
    for f in OUTPUT_DIR.glob("sf_*.csv"):
        df = pd.read_csv(f)
        obj_name = f.stem.replace("sf_", "").rstrip("s").capitalize()
        previews[obj_name] = {
            "rows": len(df),
            "columns": list(df.columns),
            "preview": df.head(10).to_dict(orient="records"),
        }

    return {
        "status": "success",
        "outputs": outputs,
        "previews": previews,
        "pipeline_state": {
            "files_uploaded": len(pipeline_state["files"]),
            "classified": pipeline_state["classification"] is not None,
            "profiled": pipeline_state["profiles"] is not None,
            "mapped": pipeline_state["mapping_spec"] is not None,
            "code_generated": pipeline_state["transformation_code"] is not None,
            "executed": pipeline_state["execution_result"] is not None,
        },
        "exceptions": pipeline_state.get("exceptions", []),
        "validation": pipeline_state.get("validation_result"),
    }


# ─── DOWNLOAD ──────────────────────────────────────────────
@app.get("/download/{filename}")
async def download_file(filename: str):
    """Download a specific output file."""
    file_path = OUTPUT_DIR / filename
    if not file_path.exists():
        raise HTTPException(404, f"File not found: {filename}")
    return FileResponse(file_path, filename=filename)


# ─── RESOLVE ───────────────────────────────────────────────
@app.post("/resolve")
async def resolve_exceptions(resolutions: List[Dict] = Body(...)):
    """Resolve flagged exceptions manually."""
    resolved = []
    remaining = list(pipeline_state.get("exceptions", []))

    for resolution in resolutions:
        idx = resolution.get("index")
        action = resolution.get("action", "approve")
        fix = resolution.get("fix")

        if idx is not None and idx < len(remaining):
            exc = remaining[idx]
            exc["resolution"] = action
            exc["fix"] = fix
            resolved.append(exc)
            log_event("resolution", "exception_resolved", {
                "index": idx, "action": action, "original": exc.get("error"),
            })

    pipeline_state["exceptions"] = [
        e for i, e in enumerate(remaining) if i not in {r.get("index") for r in resolutions}
    ]

    return {
        "status": "success",
        "resolved": len(resolved),
        "remaining": len(pipeline_state["exceptions"]),
    }


# ─── AUDIT ─────────────────────────────────────────────────
@app.get("/audit")
async def get_audit():
    """Get the full audit log."""
    return {"status": "success", "audit_log": get_audit_log()}


# ─── PIPELINE STATE ───────────────────────────────────────
@app.get("/pipeline-state")
async def get_pipeline_state():
    """Get current pipeline state for UI synchronization."""
    return {
        "files": pipeline_state["files"],
        "classification": pipeline_state["classification"],
        "profiles": pipeline_state["profiles"],
        "mapping_spec": pipeline_state["mapping_spec"],
        "has_code": pipeline_state["transformation_code"] is not None,
        "code_confidence": (pipeline_state["transformation_code"] or {}).get("confidence"),
        "executed": pipeline_state["execution_result"] is not None,
        "exceptions_count": len(pipeline_state.get("exceptions", [])),
        "validation": pipeline_state.get("validation_result"),
    }


# ─── MAPPING UPDATE (manual edit) ─────────────────────────
@app.put("/map")
async def update_mapping(updated_mapping: Dict = Body(...)):
    """Allow user to manually edit mapping spec."""
    pipeline_state["mapping_spec"] = updated_mapping
    # Save updated spec
    spec_path = OUTPUT_DIR / "mapping_spec.json"
    with open(spec_path, "w") as f:
        json.dump(updated_mapping, f, indent=2)
    log_event("mapping", "mapping_manually_updated")
    return {"status": "success", "mapping": updated_mapping}


# ─── HEALTH ───────────────────────────────────────────────
@app.get("/health")
async def health():
    return {"status": "ok", "version": "1.0.0"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
