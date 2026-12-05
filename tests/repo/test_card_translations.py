"""Keep the card's texts complete and in step with the names the integration sends."""

import json
import re
from collections.abc import Iterable
from enum import Enum
from pathlib import Path

import pytest
from roborock import RoborockCleanType, RoborockFinishReason, RoborockStartType
from roborock.data import RoborockErrorCode

from custom_components.roborock_dashboard.parsing import CleanTimelineEventType

SOURCES = Path(__file__).parents[2] / "card" / "src"
LANGUAGES = ("en", "pl")


def _load(path: str) -> dict[str, str]:
    return json.loads((SOURCES / path).read_text(encoding="utf-8"))


def _texts(language: str) -> dict[str, str]:
    return _load(f"i18n/{language}.json")


def test_both_languages_have_the_same_keys_and_placeholders() -> None:
    en, pl = (_texts(language) for language in LANGUAGES)
    assert set(en) == set(pl)
    assert all(text.strip() for text in (*en.values(), *pl.values()))
    for key, text in en.items():
        assert sorted(re.findall(r"\{\w+\}", text)) == sorted(
            re.findall(r"\{\w+\}", pl[key])
        ), key


@pytest.mark.parametrize("language", LANGUAGES)
@pytest.mark.parametrize(
    ("prefix", "names"),
    [
        ("event", CleanTimelineEventType),
        ("start_type", RoborockStartType),
        ("clean_type", RoborockCleanType),
        ("finish_reason", RoborockFinishReason),
        ("error", RoborockErrorCode),
    ],
)
def test_every_name_has_a_text(
    language: str, prefix: str, names: Iterable[Enum]
) -> None:
    texts = _texts(language)
    assert [name.name for name in names if f"{prefix}.{name.name}" not in texts] == []


def test_the_card_knows_the_error_codes() -> None:
    """The card gets errors as numbers; its table names them like the library."""
    assert _load("format/error_codes.json") == {
        str(code.value): code.name for code in RoborockErrorCode
    }
