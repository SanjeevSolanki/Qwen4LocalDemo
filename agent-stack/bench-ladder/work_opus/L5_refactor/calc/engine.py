from calc import ops

def compute(op, a, b):
    fn = ops.REGISTRY.get(op)
    if fn is None:
        raise ValueError("unknown op: " + op)
    return fn(a, b)
