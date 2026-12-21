"""Execute the real release-note generator for automatic and curated notes."""

from __future__ import annotations

import os
import re
import subprocess
import sys
import textwrap
from pathlib import Path
from urllib.parse import urlsplit

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("mode", ["changelog", "curated"])
def test_release_support_callout(tmp_path: Path, mode: str) -> None:
    workflow = (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")
    generator = workflow.split("      - name: Generate release notes\n", 1)[1]
    code = textwrap.dedent(generator.split("          python - <<'PY'\n", 1)[1].split("\n          PY", 1)[0])
    docs = tmp_path / "docs"
    docs.mkdir()
    notes = "## [9.9.9]\n\nRelease introduction.\n\n### ⚠️ Upgrade notes\n\n- Rollback is safe."
    curated = "" if mode == "changelog" else notes.replace("Release introduction.", "Curated intro.")
    (docs / "CHANGELOG.md").write_text(notes + "\n\n## [9.9.8]\nOld release.", encoding="utf-8")
    env = {
        **os.environ,
        "VERSION": "9.9.9",
        "TAG": "v9.9.9",
        "PREVIOUS_TAG": "v9.9.8",
        "CURATED_RELEASE_NOTES": curated,
        "REPOSITORY_URL": "https://github.com/Xerolux/idm-heatpump-hass",
    }
    subprocess.run([sys.executable, "-c", code], cwd=tmp_path, env=env, check=True, capture_output=True)
    result = (tmp_path / "temp_release_notes.md").read_text(encoding="utf-8")
    assert "share a diagnostic capture" not in result
    intro = "Release introduction." if mode == "changelog" else "Curated intro."
    header = result.split(intro)[1].split("### ⚠️ Upgrade notes")[0]
    assert header.index("I run on coffee.") < header.index("Sponsor on GitHub")
    targets = [urlsplit(url) for url in re.findall(r"\]\((https?://[^)\s]+)\)", header)]
    for url in (
        "https://github.com/sponsors/xerolux",
        "https://www.patreon.com/c/Xerolux",
        "https://ko-fi.com/xerolux",
        "https://www.buymeacoffee.com/xerolux",
        "https://paypal.me/xerolux",
        "https://ts.la/sebastian564489",
        "https://github.com/Xerolux/idm-heatpump-hass/stargazers",
    ):
        assert targets.count(urlsplit(url)) == 1
    assert "Leave a star on GitHub" in header
    assert "](https://www.patreon.com/c/Xerolux)" in result.split("### ☕ Support the project")[1]
    assert "v9.9.8...v9.9.9" in result
