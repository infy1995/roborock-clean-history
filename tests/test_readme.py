"""README checks."""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).parent.parent
RAW = "https://raw.githubusercontent.com/infy1995/roborock-dashboard/main/"


def test_readme_logo_files_exist() -> None:
    """Both logo images in the README point at files in the brand folder."""
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    urls = re.findall(re.escape(RAW) + r'([^"\s]+\.png)', readme)
    assert len(urls) == 2
    for url in urls:
        path = unquote(url)
        assert path.startswith("custom_components/roborock_dashboard/brand/")
        assert (ROOT / path).is_file(), path


def test_readme_my_home_assistant_links() -> None:
    """The install button points at this repository; there is no setup button."""
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert (
        "https://my.home-assistant.io/redirect/hacs_repository/"
        "?owner=infy1995&repository=roborock-dashboard&category=integration"
    ) in readme
    assert "config_flow_start" not in readme
