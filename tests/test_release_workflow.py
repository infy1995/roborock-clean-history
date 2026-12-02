"""Static checks of the release workflow (no YAML parser needed)."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).parent.parent
WORKFLOW = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")


def _release_job() -> str:
    """Return the text of the `release:` job (the last job in the file)."""
    return WORKFLOW.split("\n  release:\n", 1)[1]


def _create_step() -> str:
    """Return the `gh release create` step of the release job."""
    step = _release_job().split("- name: Create the GitHub release", 1)[1]
    assert "gh release create" in step
    return step


def test_release_notes_are_curated_section_plus_collapsed_generated_list() -> None:
    """The generated notes come from the API, are composed and passed as a file."""
    step = _create_step()
    assert "releases/generate-notes" in step
    assert "shell: bash" in step
    assert "set -euo pipefail" in step
    assert "|| true" not in step
    assert (
        "gh release list --exclude-drafts --exclude-pre-releases --limit 2"
        ' --json tagName | python3 scripts/release_notes.py previous "v$VERSION"'
    ) in step
    assert 'previous_tag_name="$previous"' in step
    assert (
        "python3 scripts/release_notes.py compose release-notes.md"
        " generated-notes.md > release-body.md"
    ) in step
    assert "--notes-file release-body.md" in step
    assert "--generate-notes" not in step


def test_release_job_checks_out_only_the_script_at_the_released_commit() -> None:
    """The script comes from the reviewed commit, not from the build artifact."""
    upload = WORKFLOW.split("- name: Upload the release files", 1)[1].split(
        "\n  release:\n", 1
    )[0]
    assert "release_notes.py" not in upload
    release = _release_job()
    checkout = release.split("- uses: actions/checkout@", 1)[1].split("- ", 1)[0]
    for option in (
        "ref: ${{ github.sha }}",
        "sparse-checkout: scripts/release_notes.py",
        "sparse-checkout-cone-mode: false",
        "persist-credentials: false",
        "fetch-depth: 1",
    ):
        assert option in checkout
    assert release.index("actions/checkout") < release.index("download-artifact")
    assert "pip install" not in release
    assert "setup-python" not in release


def test_only_the_release_job_can_write() -> None:
    """`contents: write` exists once, in the owner-only release job."""
    assert WORKFLOW.count("contents: write") == 1
    assert "contents: write" in _release_job()
    assert re.search(r"^permissions:\n  contents: read\n", WORKFLOW, re.M)
    assert "github.actor == github.repository_owner" in _release_job()


def test_release_step_interpolates_no_expressions_in_run() -> None:
    """Values reach the shell through env, never through `${{ }}` in `run:`."""
    step = _create_step()
    run_block = step.split("run:", 1)[1]
    assert "${{" not in run_block
