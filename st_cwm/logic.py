"""Three-valued monitoring on a finite, uniformly sampled trace.

Intervals use inclusive offsets from the frame at which a clause is tested.
JSON null represents missing evidence. A sample beyond the observed trace
is unknown, including when it occurs inside a temporal operator.
"""

from functools import lru_cache


def _parse(formula, signals):
    if type(formula) is bool:
        return ("constant", 2 if formula else 0)
    if isinstance(formula, str) and formula:
        if formula not in signals:
            raise ValueError(f"Unbound atom: {formula}")
        return ("atom", formula)
    if not isinstance(formula, dict) or len(formula) != 1:
        raise ValueError(f"Expected one operator, atom name or Boolean: {formula!r}")
    op, args = next(iter(formula.items()))
    if op == "not":
        return (op, _parse(args, signals))
    if op in ("and", "or") and isinstance(args, list):
        return (op, *(_parse(child, signals) for child in args))
    if op not in ("F", "G", "U") or not isinstance(args, list):
        raise ValueError(f"Unsupported operator or arguments: {op}")
    if len(args) != (4 if op == "U" else 3):
        raise ValueError(f"Wrong number of arguments for {op}")
    low, high = args[:2]
    if type(low) is not int or type(high) is not int or not 0 <= low <= high:
        raise ValueError(f"Invalid inclusive interval: {low!r}, {high!r}")
    return (op, low, high, *(_parse(child, signals) for child in args[2:]))


def _observation(value):
    if value is None:
        return 1
    if type(value) is not bool:
        raise ValueError(f"Expected true, false or null in trace: {value!r}")
    return 2 if value else 0


def monitor(formula, atoms, at=0):
    """Return 'satisfied', 'violated' or 'unknown' at a chosen sample."""
    if not isinstance(atoms, dict) or not atoms:
        raise ValueError("Provide at least one atom trace")
    signals = {name: tuple(map(_observation, values)) for name, values in atoms.items()}
    horizon = len(next(iter(signals.values())))
    if not horizon or any(len(values) != horizon for values in signals.values()):
        raise ValueError("All traces must have the same nonzero length")
    if type(at) is not int or at < 0:
        raise ValueError("Evaluation sample must be a nonnegative integer")

    @lru_cache(maxsize=None)
    def evaluate(node, frame):
        op = node[0]
        if frame >= horizon:
            return 1
        if op == "atom":
            return signals[node[1]][frame]
        if op == "constant":
            return node[1]
        if op == "not":
            return 2 - evaluate(node[1], frame)
        if op == "and":
            return min((evaluate(term, frame) for term in node[1:]), default=2)
        if op == "or":
            return max((evaluate(term, frame) for term in node[1:]), default=0)
        low, high = node[1:3]
        if op in ("F", "G"):
            reduce_window = max if op == "F" else min
            # One unknown sample represents the entire unobserved suffix.
            first, last = min(frame + low, horizon), min(frame + high, horizon)
            return reduce_window(evaluate(node[3], i) for i in range(first, last + 1))
        # In "left until right", only samples strictly before the witness need left.
        prefix, result = 2, 0
        last_observed = min(frame + high, horizon - 1)
        for i in range(frame, last_observed + 1):
            if i >= frame + low:
                result = max(result, min(prefix, evaluate(node[4], i)))
            prefix = min(prefix, evaluate(node[3], i))
        if frame + high >= horizon:
            # All unobserved witnesses have value unknown. Any earlier failure of
            # left still rules them out, including when the lower bound is beyond
            # the end of the trace.
            result = max(result, min(prefix, 1))
        return result

    return ("violated", "unknown", "satisfied")[evaluate(_parse(formula, signals), at)]
