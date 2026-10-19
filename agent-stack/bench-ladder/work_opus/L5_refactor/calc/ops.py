# Arithmetic operations registered into REGISTRY via the @op decorator.
REGISTRY = {}

def op(name):
    def register(fn):
        REGISTRY[name] = fn
        return fn
    return register

@op("add")
def add(a, b): return a + b

@op("sub")
def sub(a, b): return a - b

@op("mul")
def mul(a, b): return a * b

@op("div")
def div(a, b): return a / b

@op("pow")
def pow(a, b): return a ** b
