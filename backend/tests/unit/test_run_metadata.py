from typing import Any

import pytest

from app.core.errors import UnprocessableEntity
from app.modules.lab.run_metadata import validate_run_metadata

XRD_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "two_theta_start": {"type": "number"},
        "two_theta_end": {"type": "number"},
        "step": {"type": "number"},
        "radiation": {"type": "string", "enum": ["Cu Kα", "Mo Kα", "Co Kα"]},
    },
    "additionalProperties": True,
}


def test_valid_metadata_passes() -> None:
    validate_run_metadata(
        XRD_SCHEMA,
        {
            "two_theta_start": 10,
            "two_theta_end": 80,
            "step": 0.02,
            "radiation": "Cu Kα",
        },
    )


def test_empty_metadata_passes() -> None:
    validate_run_metadata(XRD_SCHEMA, {})


def test_extra_keys_are_allowed() -> None:
    validate_run_metadata(XRD_SCHEMA, {"step": 0.02, "sample_holder": "zero-background Si"})


def test_wrong_type_is_rejected_with_its_path() -> None:
    with pytest.raises(UnprocessableEntity) as exc_info:
        validate_run_metadata(XRD_SCHEMA, {"step": "fast"})
    details = exc_info.value.extra["details"]
    assert details[0]["loc"] == ["body", "metadata", "step"]


def test_value_outside_enum_is_rejected() -> None:
    with pytest.raises(UnprocessableEntity) as exc_info:
        validate_run_metadata(XRD_SCHEMA, {"radiation": "Fe Kα"})
    details = exc_info.value.extra["details"]
    assert details[0]["loc"] == ["body", "metadata", "radiation"]


def test_error_is_422_validation_error() -> None:
    with pytest.raises(UnprocessableEntity) as exc_info:
        validate_run_metadata(XRD_SCHEMA, {"step": "fast"})
    assert exc_info.value.status_code == 422
    assert exc_info.value.code == "VALIDATION_ERROR"


def test_at_most_20_errors_are_reported() -> None:
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {f"field_{i:02d}": {"type": "integer"} for i in range(25)},
    }
    bad_data: dict[str, Any] = {f"field_{i:02d}": "wrong" for i in range(25)}
    with pytest.raises(UnprocessableEntity) as exc_info:
        validate_run_metadata(schema, bad_data)
    details = exc_info.value.extra["details"]
    assert len(details) == 20
