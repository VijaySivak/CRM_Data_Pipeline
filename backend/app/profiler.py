import pandas as pd
import numpy as np
from pathlib import Path
from typing import Dict, Any
from app.config import UPLOAD_DIR
from app.audit import log_event


def profile_dataframe(df: pd.DataFrame, name: str = "") -> Dict[str, Any]:
    profile = {
        "name": name,
        "row_count": len(df),
        "column_count": len(df.columns),
        "columns": {},
    }

    for col in df.columns:
        series = df[col]
        col_profile = {
            "dtype": str(series.dtype),
            "non_null_count": int(series.notna().sum()),
            "null_count": int(series.isna().sum()),
            "null_percent": round(series.isna().mean() * 100, 2),
            "unique_count": int(series.nunique()),
        }

        if series.dtype in ["int64", "float64"]:
            col_profile["min"] = float(series.min()) if series.notna().any() else None
            col_profile["max"] = float(series.max()) if series.notna().any() else None
            col_profile["mean"] = round(float(series.mean()), 2) if series.notna().any() else None
            col_profile["median"] = round(float(series.median()), 2) if series.notna().any() else None
        else:
            sample_vals = series.dropna().head(5).tolist()
            col_profile["sample_values"] = [str(v) for v in sample_vals]
            avg_len = series.dropna().astype(str).str.len().mean()
            col_profile["avg_length"] = round(avg_len, 1) if not np.isnan(avg_len) else 0

        profile["columns"][col] = col_profile

    return profile


def profile_all_files(file_paths: Dict[str, Path]) -> Dict[str, Any]:
    profiles = {}
    for fname, fpath in file_paths.items():
        df = pd.read_csv(fpath)
        profiles[fname] = profile_dataframe(df, fname)
        log_event("profiling", "file_profiled", {
            "file": fname,
            "rows": len(df),
            "columns": len(df.columns),
        })
    return profiles
