import json
from pathlib import Path

import pytest

COMPONENT = (
    Path(__file__).parent.parent / "custom_components" / "roborock_clean_history"
)


def _keys(node: dict, prefix: str = "") -> set[str]:
    out: set[str] = set()
    for key, value in node.items():
        path = f"{prefix}.{key}" if prefix else key
        out |= _keys(value, path) if isinstance(value, dict) else {path}
    return out


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_english_translation_matches_strings() -> None:
    assert _load(COMPONENT / "translations" / "en.json") == _load(
        COMPONENT / "strings.json"
    )


def test_polish_translation_has_same_keys() -> None:
    assert _keys(_load(COMPONENT / "translations" / "pl.json")) == _keys(
        _load(COMPONENT / "strings.json")
    )


@pytest.mark.parametrize("reason", ["no_roborock", "single_instance_allowed"])
def test_flow_abort_reasons_have_strings(reason: str) -> None:
    for name in ("strings.json", "translations/pl.json"):
        assert reason in _load(COMPONENT / name)["config"]["abort"]
