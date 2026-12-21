"""Composable validators; validators must raise UpdateError on invalid data."""
from .errors import UpdateError

_TYPES = {"string": str, "object": dict, "array": list, "integer": int, "number": (int, float), "boolean": bool}

def object_fields(fields: dict[str, str]):
    if not isinstance(fields, dict) or any(not isinstance(k, str) or v not in _TYPES for k, v in fields.items()):
        raise UpdateError("invalid_schema")
    def validate(payload):
        if not isinstance(payload, dict):
            raise UpdateError("expected_object")
        for name, kind in fields.items():
            if name not in payload:
                raise UpdateError("missing_field")
            value = payload[name]
            expected = _TYPES[kind]
            if not isinstance(value, expected) or (kind in ("integer", "number") and isinstance(value, bool)):
                raise UpdateError("invalid_field_type")
            if kind == "string" and not value.strip():
                raise UpdateError("empty_field")
    return validate
