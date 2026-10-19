# Arithmetic operations backed by a registry/plugin system.

REGISTRY = {}


def op(name):
    """Decorator registering a function into REGISTRY under ``name``."""
    def decorator(func):
        REGISTRY[name] = func
        return func
    return decorator


@op("add")
def add(a, b):
    return a + b


@op("sub")
def sub(a, b):
    return a - b


@op("mul")
def mul(a, b):
    return a * b


@op("div")
def div(a, b):
    return a / b


@op("pow")
def pow(a, b):
    return a ** b
