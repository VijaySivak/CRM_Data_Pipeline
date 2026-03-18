import pandas as pd
import numpy as np
import re
import signal
import traceback
from datetime import datetime
from typing import Dict, Any, Optional, Callable
from app.config import TRANSFORM_TIMEOUT_SECONDS
from app.audit import log_event
from app.guardrails import validate_code, GuardrailResult


class TransformationSandbox:
    """Executes AI-generated transformation code in a restricted environment."""

    def __init__(self, code: str):
        self.code = code
        self.functions: Dict[str, Callable] = {}
        self.namespace: Dict[str, Any] = {}

    def prepare(self) -> GuardrailResult:
        """Validate and compile the code."""
        result = validate_code(self.code)
        if not result.safe:
            return result

        # Create restricted namespace
        self.namespace = {
            "pd": pd,
            "np": np,
            "re": re,
            "datetime": datetime,
            "pd_DataFrame": pd.DataFrame,
            "__builtins__": {
                "len": len,
                "str": str,
                "int": int,
                "float": float,
                "bool": bool,
                "list": list,
                "dict": dict,
                "tuple": tuple,
                "range": range,
                "enumerate": enumerate,
                "zip": zip,
                "map": map,
                "filter": filter,
                "sorted": sorted,
                "min": min,
                "max": max,
                "sum": sum,
                "abs": abs,
                "round": round,
                "isinstance": isinstance,
                "hasattr": hasattr,
                "print": print,
                "ValueError": ValueError,
                "KeyError": KeyError,
                "TypeError": TypeError,
                "Exception": Exception,
            },
        }

        try:
            exec(self.code, self.namespace)
            # Extract transform functions
            for key, val in self.namespace.items():
                if callable(val) and (key.startswith("transform_") or key.startswith("_")):
                    self.functions[key] = val

            log_event("sandbox", "code_compiled", {"functions": list(self.functions.keys())})
            return result

        except Exception as e:
            log_event("sandbox", "compilation_failed", {"error": str(e)}, status="error")
            return GuardrailResult(safe=False, issues=[f"Compilation error: {e}"], code=self.code)

    def execute(self, func_name: str, df: pd.DataFrame) -> Dict[str, Any]:
        """Execute a specific transform function with timeout."""
        if func_name not in self.functions:
            return {
                "success": False,
                "error": f"Function {func_name} not found. Available: {list(self.functions.keys())}",
                "data": None,
            }

        func = self.functions[func_name]

        try:
            # Timeout handler
            def timeout_handler(signum, frame):
                raise TimeoutError(f"Transformation timed out after {TRANSFORM_TIMEOUT_SECONDS}s")

            old_handler = signal.signal(signal.SIGALRM, timeout_handler)
            signal.alarm(TRANSFORM_TIMEOUT_SECONDS)

            try:
                result_df = func(df.copy())
                signal.alarm(0)
                signal.signal(signal.SIGALRM, old_handler)

                if not isinstance(result_df, pd.DataFrame):
                    return {
                        "success": False,
                        "error": f"Function {func_name} did not return a DataFrame",
                        "data": None,
                    }

                log_event("sandbox", "execution_success", {
                    "function": func_name,
                    "input_rows": len(df),
                    "output_rows": len(result_df),
                    "output_columns": list(result_df.columns),
                })

                return {
                    "success": True,
                    "error": None,
                    "data": result_df,
                    "row_count": len(result_df),
                    "columns": list(result_df.columns),
                }

            except TimeoutError as e:
                signal.alarm(0)
                signal.signal(signal.SIGALRM, old_handler)
                raise e

        except TimeoutError as e:
            log_event("sandbox", "execution_timeout", {"function": func_name}, status="error")
            return {"success": False, "error": str(e), "data": None}

        except Exception as e:
            tb = traceback.format_exc()
            log_event("sandbox", "execution_error", {
                "function": func_name, "error": str(e), "traceback": tb[:500]
            }, status="error")
            return {"success": False, "error": f"{type(e).__name__}: {e}", "data": None}
