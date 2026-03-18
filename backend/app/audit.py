import json
import time
from pathlib import Path
from typing import Any
from app.config import OUTPUT_DIR

AUDIT_LOG_PATH = OUTPUT_DIR / "audit_log.jsonl"


def log_event(stage: str, action: str, details: Any = None, status: str = "success"):
    entry = {
        "timestamp": time.time(),
        "iso_time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "stage": stage,
        "action": action,
        "status": status,
        "details": details,
    }
    with open(AUDIT_LOG_PATH, "a") as f:
        f.write(json.dumps(entry) + "\n")
    return entry


def get_audit_log():
    if not AUDIT_LOG_PATH.exists():
        return []
    entries = []
    with open(AUDIT_LOG_PATH, "r") as f:
        for line in f:
            line = line.strip()
            if line:
                entries.append(json.loads(line))
    return entries


def clear_audit_log():
    if AUDIT_LOG_PATH.exists():
        AUDIT_LOG_PATH.unlink()
