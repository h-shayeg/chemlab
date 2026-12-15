from typing import Any

from jsonschema import Draft202012Validator

from app.core.errors import UnprocessableEntity

_MAX_ERRORS = 20


def validate_run_metadata(schema: dict[str, Any], data: dict[str, Any]) -> None:
    validator = Draft202012Validator(schema)
    errors = sorted(
        validator.iter_errors(data),
        key=lambda err: (tuple(str(part) for part in err.absolute_path), err.message),
    )
    if not errors:
        return
    details = [
        {
            "loc": ["body", "metadata", *error.absolute_path],
            "msg": error.message,
        }
        for error in errors[:_MAX_ERRORS]
    ]
    raise UnprocessableEntity("Invalid metadata", extra={"details": details})
