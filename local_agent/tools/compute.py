"""Exact calculator and a Python runner (subprocess with timeout, figures saved automatically)."""
from __future__ import annotations

import ast
import math
import operator
import os
import subprocess
import sys
import textwrap
import uuid

from ..config import ARTIFACTS, DATA_DIR, WORKSPACE
from . import ToolContext, ToolOutput, tool

_OPERATORS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.Pow: operator.pow,
    ast.USub: operator.neg, ast.UAdd: operator.pos,
}
_FUNCTIONS = {name: getattr(math, name) for name in (
    "sqrt", "sin", "cos", "tan", "asin", "acos", "atan", "atan2", "sinh", "cosh", "tanh", "exp", "log", "log2",
    "log10", "factorial", "floor", "ceil", "gcd", "lcm", "comb", "perm", "degrees", "radians", "hypot",
)}
_FUNCTIONS.update({"abs": abs, "round": round, "min": min, "max": max, "sum": sum, "ln": math.log})
_CONSTANTS = {"pi": math.pi, "e": math.e, "tau": math.tau, "inf": math.inf}


def _evaluate(node: ast.AST):
    if isinstance(node, ast.Expression):
        return _evaluate(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPERATORS:
        left, right = _evaluate(node.left), _evaluate(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > 10000:
            raise ValueError("exponent too large")
        return _OPERATORS[type(node.op)](left, right)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPERATORS:
        return _OPERATORS[type(node.op)](_evaluate(node.operand))
    if isinstance(node, ast.Name) and node.id in _CONSTANTS:
        return _CONSTANTS[node.id]
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _FUNCTIONS:
        return _FUNCTIONS[node.func.id](*[_evaluate(arg) for arg in node.args])
    if isinstance(node, (ast.List, ast.Tuple)):
        return [_evaluate(element) for element in node.elts]
    raise ValueError(f"unsupported expression element: {ast.dump(node)[:60]}")


@tool(
    "calculate",
    "Evaluate a math expression exactly (never do arithmetic in your head). Supports + - * / // % **, "
    "sqrt, sin, cos, tan, log, ln, exp, factorial, comb, perm, gcd, lcm, pi, e.",
    group="math",
    params={"expression": {"type": "string", "description": "e.g. '(3.5*12)**2 / sqrt(7)' or 'comb(10, 3)'"}},
    required=["expression"],
    icon="calculator",
    label="Calculating",
)
def calculate(ctx: ToolContext, expression: str) -> str:
    cleaned = expression.replace("^", "**").replace("×", "*").replace("÷", "/").strip()
    result = _evaluate(ast.parse(cleaned, mode="eval"))
    if isinstance(result, float) and result.is_integer() and abs(result) < 1e15:
        result = int(result)
    return f"{expression} = {result}"


RUNNER = textwrap.dedent(
    """
    import os, sys
    os.environ.setdefault("MPLBACKEND", "Agg")
    import warnings
    warnings.filterwarnings("ignore", message=".*non-interactive.*")
    _code = open(sys.argv[1], encoding="utf-8").read()
    _prefix = sys.argv[2]
    try:
        exec(compile(_code, "<agent-code>", "exec"), {"__name__": "__main__"})
    finally:
        if "matplotlib.pyplot" in sys.modules:
            import matplotlib.pyplot as _plt
            for _i, _num in enumerate(_plt.get_fignums()):
                _plt.figure(_num).savefig(f"{_prefix}_{_i}.png", dpi=120, bbox_inches="tight")
                print(f"[figure saved: {os.path.basename(_prefix)}_{_i}.png]")
    """
)


@tool(
    "run_python",
    "Run a Python 3 script and get its printed output. Use for data analysis, statistics, simulations, algorithm "
    "checks or plots (matplotlib figures are captured and shown to the user automatically; do not call plt.show()). "
    "ALWAYS print() every number you will mention in your answer and only report printed values. "
    "numpy, pandas and matplotlib are available. The working directory is the workspace. Needs approval.",
    group="code",
    params={"code": {"type": "string", "description": "Complete Python script; use print() to output results"}},
    required=["code"],
    approval=True,
    icon="terminal",
    label="Running Python",
)
def run_python(ctx: ToolContext, code: str) -> ToolOutput:
    sandbox = DATA_DIR / "sandbox"
    sandbox.mkdir(exist_ok=True)
    run_id = uuid.uuid4().hex[:10]
    script = sandbox / f"{run_id}.py"
    runner = sandbox / "_runner.py"
    script.write_text(code, encoding="utf-8")
    runner.write_text(RUNNER, encoding="utf-8")
    prefix = ARTIFACTS / f"plot_{run_id}"
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "MPLBACKEND": "Agg"}
    try:
        completed = subprocess.run(
            [sys.executable, str(runner), str(script), str(prefix)],
            cwd=WORKSPACE, capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=60, env=env, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        stdout, stderr, code_ = completed.stdout, completed.stderr, completed.returncode
    except subprocess.TimeoutExpired as expired:
        stdout, stderr, code_ = expired.stdout or "", "Timed out after 60 seconds.", -1
    finally:
        script.unlink(missing_ok=True)
    images = sorted(ARTIFACTS.glob(f"plot_{run_id}_*.png"))
    output = (stdout or "")[-6000:]
    if stderr.strip():
        output += "\n[stderr]\n" + stderr[-3000:]
    output = output.strip() or "(no output)"
    status = "succeeded" if code_ == 0 else f"failed (exit code {code_})"
    display = {"kind": "code", "exit_code": code_, "images": [f"/artifacts/{p.name}" for p in images]}
    note = (
        f"\n{len(images)} figure(s) are already displayed to the user — do not add image links or markdown images."
        if images else ""
    )
    if not (stdout or "").strip() and code_ == 0:
        note += "\nNothing was printed: if you need a value, run again with print()."
    return ToolOutput(f"Python {status}.\n{output}{note}", display=display)
