"""The stability page must carry a release decision for the newest stable cut.

``docs/wiki/Stability-and-Release-Readiness.md`` (and its German mirror) is
the hand-written record of what was verified before a stable tag was cut —
deliberately stricter than the changelog. Nothing generates it; like the
wiki changelog summary, it is written in the release pull request, and these
tests keep that contract enforced: the moment ``docs/CHANGELOG.md`` names a
newer stable version, both stability pages must open its release decision
(``## <version> release decision`` / ``## Release-Entscheidung zu <version>``),
or the build fails.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CHANGELOG = ROOT / "docs" / "CHANGELOG.md"
STABILITY_PAGES = {
    "en": (
        ROOT / "docs" / "wiki" / "Stability-and-Release-Readiness.md",
        "## {version} release decision",
    ),
    "de": (
        ROOT / "docs" / "wiki" / "de" / "Stability-and-Release-Readiness.md",
        "## Release-Entscheidung zu {version}",
    ),
}


def _newest_stable_version() -> str:
    """Return the newest changelog version without a prerelease suffix."""
    for match in re.finditer(r"^## \[([0-9][^\]]+)\]", CHANGELOG.read_text(encoding="utf-8"), re.MULTILINE):
        version = match.group(1)
        if "-" not in version:
            return version
    raise AssertionError("docs/CHANGELOG.md has no stable (non-prerelease) section")


def test_stability_pages_decide_the_newest_stable_release() -> None:
    version = _newest_stable_version()
    for language, (page, template) in STABILITY_PAGES.items():
        text = page.read_text(encoding="utf-8")
        expected = template.format(version=version)
        assert expected in text, (
            f"{page} does not carry '{expected}'. Record the {language.upper()} release "
            f"decision for {version} in the same pull request that cuts the release."
        )


def test_stability_decision_is_not_left_below_earlier_heading() -> None:
    """The newest decision owns its own section, above 'Earlier release decisions'."""
    version = _newest_stable_version()
    for page, template in STABILITY_PAGES.values():
        text = page.read_text(encoding="utf-8")
        decision = text.find(template.format(version=version))
        earlier = (
            text.find("## Earlier release decisions")
            if "Earlier release decisions" in text
            else text.find("## Frühere Release-Entscheidungen")
        )
        assert decision != -1 and earlier != -1
        assert decision < earlier, f"{page}: the {version} decision belongs above the earlier-decisions section"


def test_newest_stable_skips_unreleased_and_prereleases(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    changelog = tmp_path / "CHANGELOG.md"
    changelog.write_text("## [Unreleased]\n\n## [9.0.0-b1]\n\n## [8.0.0]\n", encoding="utf-8")
    monkeypatch.setattr(f"{__name__}.CHANGELOG", changelog)
    assert _newest_stable_version() == "8.0.0"


#: The oldest release whose decision both pages keep as a section of its own.
#: Earlier history keeps the gaps it was published with.
_DECIDED_FROM = "0.21.0"


def test_every_decided_release_keeps_its_own_decision() -> None:
    """Adding the next decision must stand above the previous heading, not replace it.

    The 0.29.0, 0.30.0 and 0.30.1 decisions lost their headings the same way
    as the wiki changelog entries: each release overwrote the heading of the
    release before it, and only the newest decision was ever checked.
    """
    versions = re.findall(r"^## \[([0-9][^\]]+)\]", CHANGELOG.read_text(encoding="utf-8"), re.MULTILINE)
    stable = [version for version in versions if "-" not in version]
    assert _DECIDED_FROM in stable, f"docs/CHANGELOG.md has no {_DECIDED_FROM} section to stop at"
    decided = stable[: stable.index(_DECIDED_FROM) + 1]
    for page, template in STABILITY_PAGES.values():
        text = page.read_text(encoding="utf-8")
        lost = [version for version in decided if template.format(version=version) not in text]
        assert not lost, f"{page} has no release decision for {lost}; each needs a heading of its own, newest first."
