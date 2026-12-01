"""Run known, bounded policies. Scoring modules are never imported by this phase."""
from time import perf_counter_ns

from .controller import diagnose, execute, step

METHODS = ("direct", "masked", "verifier")


def capture(cases):
    observations, times = [], {}
    for case in cases:
        inputs = case["inputs"]
        original = case["provisional"]
        row = dict(case, conditions={}, diagnostics={})
        times[case["id"]] = {}
        try:
            row["initial"] = execute(inputs, original)
        except (ValueError, ArithmeticError) as exc:
            row["initial"] = None
            row["initial_error"] = type(exc).__name__
        for mode in METHODS:
            began = perf_counter_ns()
            try:
                if row["initial"] is None:
                    result = dict(status="not_run", reason="initial execution failed")
                else:
                    if mode == "direct":
                        result = dict(program=dict(original), actions=[], feedback=None, observed=row["initial"])
                    else:
                        result = step(dict(inputs), dict(original), mode)
                    result["final"] = execute(inputs, result["program"])
                    result["status"] = "complete"
            except TimeoutError:
                result = dict(status="timeout", reason="local deadline")
            except (ValueError, ArithmeticError) as exc:
                result = dict(status="invalid_output", reason=type(exc).__name__)
            row["conditions"][mode] = result
            times[case["id"]][mode] = perf_counter_ns() - began
        if row["initial"] is not None:
            # Pass only final balances to the black-box final diagnostic.
            row["diagnostics"]["final"] = diagnose(inputs, {"output": row["initial"]["output"]}, "final")
            row["diagnostics"]["intermediate"] = diagnose(inputs, row["initial"], "intermediate")
        else:
            for mode in ("final", "intermediate"):
                row["diagnostics"][mode] = {"diagnosis":"not_run","checks":[],"feedback":None}
        observations.append(row)
    return observations, times
