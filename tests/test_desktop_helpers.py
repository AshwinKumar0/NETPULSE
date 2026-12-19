"""Desktop export bridge helpers: key validation and atomic writes."""

import pytest

from desktop import export_key_valid, write_export


@pytest.mark.parametrize(
    "key,valid",
    [
        ("management", True),
        ("3f8a2b1c-1234-4abc-9def-0123456789ab", True),
        ("abc123", True),
        ("../secret", False),
        ("a/b", False),
        ("a\\b", False),
        ("a b", False),
        ("", False),
        ("--run", False),
        (None, False),
        (123, False),
    ],
)
def test_export_key_validation(key, valid):
    assert export_key_valid(key) is valid


def test_write_export_replaces_atomically(tmp_path):
    target = tmp_path / "report.json"
    target.write_text("old", encoding="utf8")
    write_export(target, "new-content")
    assert target.read_text(encoding="utf8") == "new-content"
    assert not list(tmp_path.glob("*.tmp-*"))
