from calc import ops


def compute(op_name, a, b):
    # Registry-backed dispatch: look up the op by name.
    func = ops.REGISTRY.get(op_name)
    if func is None:
        raise ValueError("unknown op: " + op_name)
    return func(a, b)
