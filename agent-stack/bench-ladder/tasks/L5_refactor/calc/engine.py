from calc import ops
def compute(op, a, b):
    # Hard-coded dispatch. Extend this to a registry (see PROMPT).
    if op == "add": return ops.add(a, b)
    elif op == "sub": return ops.sub(a, b)
    elif op == "mul": return ops.mul(a, b)
    raise ValueError("unknown op: " + op)
