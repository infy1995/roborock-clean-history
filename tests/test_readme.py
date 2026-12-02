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
