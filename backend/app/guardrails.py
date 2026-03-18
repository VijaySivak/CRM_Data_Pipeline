import ast
import re
from typing import Dict, Any, List, Tuple
from app.audit import log_event

FORBIDDEN_MODULES = {"os", "sys", "subprocess", "shutil", "pathlib", "socket",
                      "http", "urllib", "requests", "importlib", "ctypes",
                      "pickle", "shelve", "tempfile", "glob", "signal"}

FORBIDDEN_BUILTINS = {"open", "exec", "eval", "compile", "__import__",
                       "globals", "locals", "getattr", "setattr", "delattr",
                       "breakpoint", "exit", "quit"}

FORBIDDEN_PATTERNS = [
    r"os\.", r"sys\.", r"subprocess\.", r"__import__",
    r"open\s*\(", r"eval\s*\(", r"exec\s*\(", r"compile\s*\(",
    r"environ", r"getenv",
]

ALLOWED_IMPORTS = {"pandas", "pd", "numpy", "np", "re", "datetime", "math"}


class GuardrailResult:
    def __init__(self, safe: bool, issues: List[str], code: str = ""):
        self.safe = safe
        self.issues = issues
        self.code = code

    def to_dict(self):
        return {"safe": self.safe, "issues": self.issues}


def validate_code(code: str) -> GuardrailResult:
    issues = []

    # Step 1: Regex pattern check
    for pattern in FORBIDDEN_PATTERNS:
        if re.search(pattern, code):
            issues.append(f"Forbidden pattern detected: {pattern}")

    # Step 2: AST analysis
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        issues.append(f"Syntax error: {e}")
        log_event("guardrails", "validation_failed", {"reason": "syntax_error", "error": str(e)}, status="error")
        return GuardrailResult(safe=False, issues=issues, code=code)

    for node in ast.walk(tree):
        # Check imports
        if isinstance(node, ast.Import):
            for alias in node.names:
                mod = alias.name.split(".")[0]
                if mod in FORBIDDEN_MODULES:
                    issues.append(f"Forbidden import: {alias.name}")
                elif mod not in ALLOWED_IMPORTS:
                    issues.append(f"Unallowed import: {alias.name}")

        elif isinstance(node, ast.ImportFrom):
            if node.module:
                mod = node.module.split(".")[0]
                if mod in FORBIDDEN_MODULES:
                    issues.append(f"Forbidden import from: {node.module}")
                elif mod not in ALLOWED_IMPORTS:
                    issues.append(f"Unallowed import from: {node.module}")

        # Check function calls
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                if node.func.id in FORBIDDEN_BUILTINS:
                    issues.append(f"Forbidden builtin call: {node.func.id}()")
            elif isinstance(node.func, ast.Attribute):
                if isinstance(node.func.value, ast.Name):
                    if node.func.value.id in FORBIDDEN_MODULES:
                        issues.append(f"Forbidden module call: {node.func.value.id}.{node.func.attr}()")

        # Check for string exec-like patterns
        elif isinstance(node, ast.Attribute):
            if node.attr in ("system", "popen", "environ"):
                issues.append(f"Forbidden attribute access: .{node.attr}")

    # Step 3: Verify function signatures
    functions = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]
    transform_funcs = [f for f in functions if f.name.startswith("transform_")]

    if not transform_funcs and not any(f.name.startswith("_") for f in functions):
        issues.append("No transform_<entity> functions found")

    for func in transform_funcs:
        args = func.args
        if len(args.args) < 1:
            issues.append(f"Function {func.name} must accept at least one argument (df)")

    safe = len(issues) == 0
    log_event("guardrails", "code_validated", {
        "safe": safe,
        "issues_count": len(issues),
        "issues": issues[:5],
    })

    return GuardrailResult(safe=safe, issues=issues, code=code)
