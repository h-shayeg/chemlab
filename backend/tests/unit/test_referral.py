import pytest

from app.core.ids import new_ref_code
from app.modules.workspaces.referral import parse_ref_code


@pytest.mark.parametrize(
    ("start_param", "expected"),
    [
        ("ref_abc23", "abc23"),
        (None, None),
        ("", None),
        ("ref_", None),
        ("inv_abc23", None),
        ("abc23", None),
        ("ref_a b", None),
        ("ref_" + "a" * 61, None),
    ],
)
def test_parse_ref_code(start_param: str | None, expected: str | None) -> None:
    assert parse_ref_code(start_param) == expected


def test_new_ref_code_is_a_valid_start_param() -> None:
    code = new_ref_code()
    assert len(code) == 10
    assert parse_ref_code(f"ref_{code}") == code
