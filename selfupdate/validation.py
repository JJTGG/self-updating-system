"""Composable validators; validators must raise UpdateError on invalid data."""
from .errors import UpdateError

_TYPES = {"string": str, "object": dict, "array": list, "integer": int, "number": (int, float), "boolean": bool}

def object_fields(fields: dict[str, str]):
    if not isinstance(fields, dict) or any(not isinstance(k, str) or not isinstance(v, str) or v not in _TYPES for k, v in fields.items()):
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


def all_of(*validators):
    """Compose independent validators in deterministic order."""
    if not validators or any(not callable(v) for v in validators):
        raise UpdateError("invalid_schema")
    def validate(payload):
        for validator in validators:
            validator(payload)
    return validate


def field(name, validator):
    """Apply a nested validator to a required object field."""
    if not isinstance(name, str) or not name or not callable(validator):
        raise UpdateError("invalid_schema")
    def validate(payload):
        if not isinstance(payload, dict):
            raise UpdateError("expected_object")
        if name not in payload:
            raise UpdateError("missing_field")
        validator(payload[name])
    return validate


def array_items(validator, *, min_items=0, max_items=10000):
    if not callable(validator) or type(min_items) is not int or type(max_items) is not int or not 0 <= min_items <= max_items:
        raise UpdateError("invalid_schema")
    def validate(payload):
        if not isinstance(payload, list):
            raise UpdateError("expected_array")
        if not min_items <= len(payload) <= max_items:
            raise UpdateError("invalid_array_length")
        for item in payload:
            validator(item)
    return validate
