"""Model identifiers and structured output schema. No login or network code."""

MODELS = ("gpt-6.1-terra", "gpt-6.2-sol", "gpt-6.3-astra", "gpt-6-luna")


def schema(fields):
    item = {
        "type": "object",
        "properties": fields,
        "required": list(fields),
        "additionalProperties": False,
    }
    return {
        "type": "object",
        "properties": {"answers": {"type": "array", "items": item}},
        "required": ["answers"],
        "additionalProperties": False,
    }
