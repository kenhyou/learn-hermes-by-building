"""A calculator tool that self-reigster at import time"""

import json

from tools.registry import register

CALCULATOR_SCHEMA = {
    "description": "Evaluate a basic arithmetic operation on two numbers.",
    "parameters": {
        "type": "object",
        "properties": {
            "op": {"type": "string", "enum": ["add", "sub", "mul", "div"]},
            "a": {"type": "number"},
            "b": {"type": "number"},
        },
        "required": ["op", "a", "b"],
    },
}


def calculate(args: dict, **kwargs) -> str:
    op, a, b = args["op"], args["a"], args["b"]
    if op == "add":
        result = a + b
    elif op == "sub":
        result = a - b
    elif op == "mul":
        result = a * b
    elif op == "div":
        if b == 0:
            return json.dumps({"error": "Cannot divide by zero"})
        result = a / b
    else:
        return json.dumps({"error": f"Unknown operator: {op}"})

    return str(result)


register("calculate", CALCULATOR_SCHEMA, calculate)
