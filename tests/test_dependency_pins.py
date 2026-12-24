"""Tests for the runtime dependency pin check and its automated update."""

from __future__ import annotations

import io
import json
import re
from pathlib import Path

import pytest

from scripts import check_dependency_pins as pins

ROOT = Path(__file__).resolve().parents[1]

# Documents that keep the versions of the release they describe.  They must
# never be rewritten by an update, which is why they are not in PIN_DOCUMENTS.
HISTORY_PREFIXES = (
    "docs/CHANGELOG.md",
    "docs/wiki/Changelog.md",
    "docs/wiki/de/Changelog.md",
    "docs/release-evidence/",
    "docs/dev/modbus-transport-preparation.md",
    # An audit records which revision was reviewed, pinned dependencies
    # included. Rewriting that baseline on the next dependency bump would
    # claim the audit covered a version it never saw.
    "docs/dev/code-audit-",
)


def _payload(*versions: str, yanked: tuple[str, ...] = ()) -> dict:
    """Build a PyPI-shaped release index for the given versions."""
    return {
        "releases": {version: [{"filename": f"pkg-{version}.whl", "yanked": version in yanked}] for version in versions}
    }


def test_requirement_parsing_keeps_extras_and_specifier() -> None:
    # Deliberately not the version the manifest pins: this file must not read as
    # a document that states the current pins.
    requirement = pins.parse_requirement("tmodbus[async-serial]==0.4.2")

    assert requirement.name == "tmodbus"
    assert requirement.extras == "async-serial"
    assert requirement.pinned_version == "0.4.2"
    assert requirement.with_version("0.6.0") == "tmodbus[async-serial]==0.6.0"


def test_range_requirement_has_no_pinned_version() -> None:
    requirement = pins.parse_requirement("pymodbus>=3.12.1,<4.0")

    assert requirement.name == "pymodbus"
    assert requirement.extras is None
    assert requirement.pinned_version is None


def test_manifest_requirements_are_all_parsable() -> None:
    """The shipped manifest must stay readable by the check."""
    requirements = pins.manifest_requirements()

    assert {requirement.name for requirement in requirements} >= {
        "modbus-connection",
        "tmodbus",
        "idm-heatpump-api",
    }


def test_prereleases_are_never_selected_for_a_stable_pin() -> None:
    """The alpha this repository was stuck on must not be reachable again.

    ``modbus-connection`` published 8.9.0a1..a4 alongside stable releases; a
    stable pin must resolve to the newest stable, never to an alpha.
    """
    payload = _payload("8.9.0", "9.1.0", "9.2.0a1")

    assert str(pins.latest_version(payload, allow_prerelease=False)) == "9.1.0"
    assert str(pins.latest_version(payload, allow_prerelease=True)) == "9.2.0a1"


def test_yanked_and_fileless_releases_are_not_candidates() -> None:
    payload = _payload("1.0.0", "1.1.0", yanked=("1.1.0",))
    payload["releases"]["1.2.0"] = []

    assert str(pins.latest_version(payload, allow_prerelease=False)) == "1.0.0"


def test_newer_release_marks_the_pin_stale() -> None:
    requirement = pins.parse_requirement("modbus-connection==9.0.0")

    finding = pins.evaluate(requirement, _payload("9.0.0", "9.1.0"))

    assert finding.status == "stale"
    assert finding.is_stale
    assert finding.latest == "9.1.0"


def test_current_pin_is_not_stale() -> None:
    requirement = pins.parse_requirement("modbus-connection==9.1.0")

    finding = pins.evaluate(requirement, _payload("9.0.0", "9.1.0"))

    assert finding.status == "current"
    assert not finding.is_stale


def test_version_range_is_reported_but_never_stale() -> None:
    """Widening a range is a compatibility decision, not an automated bump."""
    requirement = pins.parse_requirement("pymodbus>=3.12.1,<4.0")

    finding = pins.evaluate(requirement, _payload("3.15.0", "8.9.0"))

    assert finding.status == "range"
    assert not finding.is_stale


def test_unreachable_index_never_fails_the_check() -> None:
    """A PyPI outage must not block a release."""
    requirement = pins.parse_requirement("modbus-connection==9.1.0")

    finding = pins.evaluate(requirement, None)

    assert finding.status == "unknown"
    assert not finding.is_stale


def _write(root: Path, relative: str, text: str) -> Path:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def test_update_rewrites_manifest_and_documents(tmp_path: Path) -> None:
    manifest = _write(
        tmp_path,
        "custom_components/idm_heatpump/manifest.json",
        json.dumps(
            {
                "domain": "idm_heatpump",
                "codeowners": ["@xerolux"],
                "requirements": ["modbus-connection==9.0.0", "pymodbus>=3.12.1,<4.0"],
                "version": "0.15.0-beta.1",
            },
            indent=2,
        )
        + "\n",
    )
    readme = _write(
        tmp_path,
        "README.md",
        "uses `modbus-connection==9.0.0` here\n"
        "    |       +-- modbus-connection 9.0.0 + tmodbus 0.4.0\n"
        "version 9.0.0 is the transport library version\n"
        "unrelated: since modbus-connection 8.5.0 the backend imports serialx\n",
    )

    changed = pins.apply_update(pins.parse_requirement("modbus-connection==9.0.0"), "9.1.0", root=tmp_path)

    assert json.loads(manifest.read_text(encoding="utf-8"))["requirements"][0] == "modbus-connection==9.1.0"
    assert "custom_components/idm_heatpump/manifest.json" in changed[0]
    assert "README.md" in changed

    text = readme.read_text(encoding="utf-8")
    assert "`modbus-connection==9.1.0`" in text
    assert "modbus-connection 9.1.0 + tmodbus 0.4.0" in text
    assert "version 9.1.0 is the transport library version" in text
    # A version named as history stays untouched.
    assert "since modbus-connection 8.5.0 the backend imports serialx" in text


def test_update_keeps_untouched_manifest_formatting(tmp_path: Path) -> None:
    """A bump must not reflow the manifest — that would hide the real diff."""
    manifest = _write(
        tmp_path,
        "custom_components/idm_heatpump/manifest.json",
        '{\n  "codeowners": ["@xerolux"],\n  "requirements": ["tmodbus[async-serial]==0.4.0"]\n}\n',
    )

    pins.apply_update(pins.parse_requirement("tmodbus[async-serial]==0.4.0"), "0.4.1", root=tmp_path)

    assert manifest.read_text(encoding="utf-8") == (
        '{\n  "codeowners": ["@xerolux"],\n  "requirements": ["tmodbus[async-serial]==0.4.1"]\n}\n'
    )


def test_update_fails_loudly_when_a_document_keeps_the_old_pin(tmp_path: Path, monkeypatch) -> None:
    """A half-finished rewrite must fail the workflow, not reach a pull request.

    Here the document spells the pin with spaces around ``==``, which the plain
    requirement replacement does not cover — exactly the kind of spelling that
    would otherwise leave a stale version in the docs.
    """
    _write(
        tmp_path,
        "custom_components/idm_heatpump/manifest.json",
        '{\n  "requirements": ["modbus-connection==9.0.0"]\n}\n',
    )
    _write(tmp_path, "docs/pinned.md", "pinned to `modbus-connection == 9.0.0`\n")
    monkeypatch.setattr(pins, "PIN_DOCUMENTS", ("docs/pinned.md",))

    with pytest.raises(RuntimeError, match="still stated"):
        pins.apply_update(pins.parse_requirement("modbus-connection==9.0.0"), "9.1.0", root=tmp_path)


def test_residual_mentions_finds_prose_and_requirement_spellings(tmp_path: Path, monkeypatch) -> None:
    _write(tmp_path, "docs/a.md", "runtime `modbus-connection==9.0.0`\n")
    _write(tmp_path, "docs/b.md", "the tree shows modbus-connection 9.0.0 next to tmodbus\n")
    _write(tmp_path, "docs/c.md", "history: modbus-connection 8.9.0a3 was the old alpha\n")
    monkeypatch.setattr(pins, "PIN_DOCUMENTS", ("docs/a.md", "docs/b.md", "docs/c.md"))

    assert pins.residual_mentions(tmp_path, "modbus-connection", "9.0.0") == ["docs/a.md", "docs/b.md"]


def _repository_documents() -> list[Path]:
    """Return the Markdown and test files a pin statement could hide in."""
    skip = {".git", "__pycache__", ".mypy_cache", ".ruff_cache", ".pytest_cache", "node_modules"}
    found = []
    for path in ROOT.rglob("*"):
        if any(part in skip for part in path.parts):
            continue
        if path.is_file() and (path.suffix == ".md" or (path.suffix == ".py" and path.parent.name == "tests")):
            found.append(path)
    return found


def test_every_document_stating_a_pin_is_covered_by_the_updater() -> None:
    """A new document naming the pins must not silently escape the automation.

    Without this, a bump would update fifteen files and leave the sixteenth
    claiming a version the integration no longer ships — the failure mode that
    made the stale alpha pin so easy to miss in the first place.
    """
    transport = [req for req in pins.manifest_requirements() if req.name in pins.UPDATABLE]
    assert transport, "expected transport requirements in the manifest"

    uncovered = set()
    for path in _repository_documents():
        relative = path.relative_to(ROOT).as_posix()
        if relative in pins.PIN_DOCUMENTS or relative.startswith(HISTORY_PREFIXES):
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        if any(requirement.raw in text for requirement in transport):
            uncovered.add(relative)

    assert not uncovered, (
        f"These documents state the transport pins but are not updated automatically: {sorted(uncovered)}. "
        "Add them to PIN_DOCUMENTS in scripts/check_dependency_pins.py, or to HISTORY_PREFIXES if they are history."
    )


def test_the_api_pin_is_updated_by_automation_too() -> None:
    """The API pin used to be the one nothing checked on a schedule."""
    assert "idm-heatpump-api" in pins.UPDATABLE

    names = {requirement.name for requirement in pins.manifest_requirements()}
    assert set(pins.UPDATABLE) >= names - {"pymodbus"}


def test_history_statements_survive_an_update(tmp_path: Path, monkeypatch) -> None:
    """A sentence dating a change keeps its version; the pin next to it moves."""
    _write(
        tmp_path,
        "custom_components/idm_heatpump/manifest.json",
        '{\n  "requirements": ["idm-heatpump-api[web]==1.4.0"]\n}\n',
    )
    document = _write(
        tmp_path,
        "docs/pins.md",
        "current: `idm-heatpump-api[web]==1.4.0`\n"
        "pymodbus is gone as of `idm-heatpump-api` 1.4.0 / integration 0.16.0.\n"
        "Released with `idm-heatpump-api[web]==1.4.0`.\n",
    )
    monkeypatch.setattr(pins, "PIN_DOCUMENTS", ("docs/pins.md",))
    monkeypatch.setattr(
        pins,
        "HISTORY_STATEMENTS",
        {
            "docs/pins.md": (
                r"pymodbus is gone as of `idm-heatpump-api` [0-9][0-9a-z.]*",
                r"Released with `idm-heatpump-api\[web\]==[0-9.]+`\.",
            )
        },
    )

    pins.apply_update(pins.parse_requirement("idm-heatpump-api[web]==1.4.0"), "1.5.0", root=tmp_path)

    text = document.read_text(encoding="utf-8")
    assert "current: `idm-heatpump-api[web]==1.5.0`" in text
    assert "pymodbus is gone as of `idm-heatpump-api` 1.4.0" in text
    assert "Released with `idm-heatpump-api[web]==1.4.0`." in text


def test_a_history_statement_never_hides_a_half_finished_rewrite(tmp_path: Path, monkeypatch) -> None:
    """Masking one sentence must not mask the rest of the document."""
    _write(tmp_path, "docs/pins.md", "history: gone as of 9.0.0\nstill here: `modbus-connection == 9.0.0`\n")
    monkeypatch.setattr(pins, "PIN_DOCUMENTS", ("docs/pins.md",))
    monkeypatch.setattr(pins, "HISTORY_STATEMENTS", {"docs/pins.md": (r"history: gone as of [0-9.]+",)})

    assert pins.residual_mentions(tmp_path, "modbus-connection", "9.0.0") == ["docs/pins.md"]


def test_the_repository_history_statements_are_anchored_on_real_sentences() -> None:
    """A pattern that matches nothing is a mask nobody notices going stale."""
    for relative_path, patterns in pins.HISTORY_STATEMENTS.items():
        text = (ROOT / relative_path).read_text(encoding="utf-8")
        for pattern in patterns:
            assert re.search(pattern, text), f"{relative_path}: {pattern} matches nothing"


@pytest.mark.parametrize(
    "relative_path",
    ["docs/dev/open-work-audit.md", "docs/wiki/de/Stability-and-Release-Readiness.md"],
)
def test_api_pin_update_preserves_recorded_release_versions(tmp_path: Path, monkeypatch, relative_path: str) -> None:
    """A pin bump changes current claims while preserving dated release evidence."""
    original = (ROOT / relative_path).read_text(encoding="utf-8")
    patterns = pins.HISTORY_STATEMENTS[relative_path]
    history = [re.findall(pattern, original) for pattern in patterns]
    _write(tmp_path, relative_path, original)
    requirement = next(item for item in pins.manifest_requirements() if item.name == "idm-heatpump-api")
    _write(tmp_path, "custom_components/idm_heatpump/manifest.json", json.dumps({"requirements": [requirement.raw]}))
    monkeypatch.setattr(pins, "PIN_DOCUMENTS", (relative_path,))

    pins.apply_update(requirement, "99.0.0", root=tmp_path)

    updated = (tmp_path / relative_path).read_text(encoding="utf-8")
    assert "99.0.0" in updated
    assert [re.findall(pattern, updated) for pattern in patterns] == history


def test_bump_kind_separates_a_breaking_release_from_a_routine_one() -> None:
    assert pins.bump_kind("1.2.3", "2.0.0") == "major"
    assert pins.bump_kind("1.2.3", "1.3.0") == "minor"
    assert pins.bump_kind("1.2.3", "1.2.4") == "patch"
    assert pins.bump_kind("1.2.3", "1.2.3.post1") == "other"
    assert pins.bump_kind("not-a-version", "1.0.0") == "unknown"


def test_set_argument_refuses_anything_but_a_stable_release() -> None:
    assert pins.parse_set_argument("idm-heatpump-api==1.5.0") == ("idm-heatpump-api", "1.5.0")

    for rejected in ("idm-heatpump-api==1.5.0b1", "idm-heatpump-api==1.5", "idm-heatpump-api", "==1.5.0"):
        with pytest.raises(ValueError):
            pins.parse_set_argument(rejected)


def test_set_writes_a_report_the_workflow_can_read(tmp_path: Path, monkeypatch) -> None:
    manifest = _write(
        tmp_path,
        "custom_components/idm_heatpump/manifest.json",
        '{\n  "requirements": ["idm-heatpump-api[web]==1.4.0"]\n}\n',
    )
    monkeypatch.setattr(pins, "ROOT", tmp_path)
    monkeypatch.setattr(pins, "MANIFEST_PATH", manifest)
    monkeypatch.setattr(pins, "PIN_DOCUMENTS", ())
    report = tmp_path / "report.json"

    assert pins.main(["--set", "idm-heatpump-api==9.0.0", "--report", str(report)]) == 0

    update = json.loads(report.read_text(encoding="utf-8"))[0]
    assert update == {
        "name": "idm-heatpump-api",
        "from": "1.4.0",
        "to": "9.0.0",
        "bump": "major",
        "requirement": "idm-heatpump-api[web]==9.0.0",
        "changed": ["custom_components/idm_heatpump/manifest.json"],
    }


def test_set_refuses_a_distribution_the_manifest_does_not_pin(tmp_path: Path, monkeypatch) -> None:
    manifest = _write(
        tmp_path,
        "custom_components/idm_heatpump/manifest.json",
        '{\n  "requirements": ["idm-heatpump-api[web]==1.4.0"]\n}\n',
    )
    monkeypatch.setattr(pins, "MANIFEST_PATH", manifest)

    assert pins.main(["--set", "requests==2.32.0"]) == 2


def test_update_can_be_restricted_to_one_distribution(tmp_path: Path, monkeypatch) -> None:
    """The pipeline bumps everything; a maintainer may want one library only."""
    manifest = _write(
        tmp_path,
        "custom_components/idm_heatpump/manifest.json",
        '{\n  "requirements": ["modbus-connection==9.0.0", "tmodbus[async-serial]==0.4.0"]\n}\n',
    )
    monkeypatch.setattr(pins, "ROOT", tmp_path)
    monkeypatch.setattr(pins, "MANIFEST_PATH", manifest)
    monkeypatch.setattr(pins, "PIN_DOCUMENTS", ())
    monkeypatch.setattr(pins, "fetch_project", lambda name: _payload("9.0.0", "9.1.0", "0.4.0", "0.5.0"))
    report = tmp_path / "report.json"

    assert pins.main(["--update", "--only", "tmodbus", "--report", str(report)]) == 0

    updates = json.loads(report.read_text(encoding="utf-8"))
    assert [update["name"] for update in updates] == ["tmodbus"]
    assert json.loads(manifest.read_text(encoding="utf-8"))["requirements"][0] == "modbus-connection==9.0.0"


def test_readiness_history_does_not_block_future_dependency_updates(tmp_path: Path, monkeypatch) -> None:
    """The release history and the current pair coexist through consecutive bumps."""
    path = "docs/wiki/Stability-and-Release-Readiness.md"
    current = (ROOT / path).read_text(encoding="utf-8")
    _write(tmp_path, path, current)
    requirements = pins.manifest_requirements()
    _write(
        tmp_path,
        "custom_components/idm_heatpump/manifest.json",
        json.dumps({"requirements": [r.raw for r in requirements]}),
    )
    monkeypatch.setattr(pins, "PIN_DOCUMENTS", (path,))
    for requirement in requirements:
        if requirement.name in {"idm-heatpump-api", "modbus-connection"}:
            pins.apply_update(requirement, "99.0.0", root=tmp_path)
    result = (tmp_path / path).read_text(encoding="utf-8")
    assert "`idm-heatpump-api` `99.0.0` form the current" in result
    assert "`beta.4`, on `idm-heatpump-api` `2.1.1` and `modbus-connection` `4.11.1`." in result


def test_a_future_api_bump_rewrites_every_pin_document(tmp_path: Path, monkeypatch) -> None:
    """A bump of main as it is must finish: every dated sentence in a pin document is registered."""
    pin_documents = tuple(path for path in pins.PIN_DOCUMENTS if (ROOT / path).exists())
    for relative_path in pin_documents:
        _write(tmp_path, relative_path, (ROOT / relative_path).read_text(encoding="utf-8"))
    requirement = next(item for item in pins.manifest_requirements() if item.name == "idm-heatpump-api")
    _write(tmp_path, "custom_components/idm_heatpump/manifest.json", json.dumps({"requirements": [requirement.raw]}))
    monkeypatch.setattr(pins, "PIN_DOCUMENTS", pin_documents)

    pins.apply_update(requirement, "99.0.0", root=tmp_path)

    guidance = (tmp_path / "AGENTS.md").read_text(encoding="utf-8")
    assert "idm-heatpump-api[web]==99.0.0" in guidance
    assert "since idm-heatpump-api 2.26.0 the API raises them after those retries" in guidance


def test_ha_owned_minimum_parsing_and_rendering() -> None:
    """The transport packages are Home-Assistant-owned minimum requirements."""
    requirement = pins.parse_requirement("modbus-connection>=9.0.0")

    assert requirement.is_ha_owned_minimum
    assert requirement.floor_version == "9.0.0"
    assert requirement.pinned_version is None
    assert requirement.with_version("9.1.0") == "modbus-connection>=9.1.0"

    extras = pins.parse_requirement("tmodbus[async-serial]>=0.4.9")
    assert extras.is_ha_owned_minimum
    assert extras.with_version("0.5.0") == "tmodbus[async-serial]>=0.5.0"


def test_a_range_of_a_foreign_package_is_not_an_ha_owned_minimum() -> None:
    """Only the two transport names get minimum semantics; other ranges stay ranges."""
    requirement = pins.parse_requirement("pymodbus>=3.12.1")

    assert not requirement.is_ha_owned_minimum
    assert requirement.floor_version is None


def test_ha_owned_minimum_goes_stale_within_its_major() -> None:
    requirement = pins.parse_requirement("modbus-connection>=9.0.0")

    finding = pins.evaluate(requirement, _payload("9.0.0", "9.1.0"))

    assert finding.status == "stale"
    assert finding.latest == "9.1.0"


def test_ha_owned_minimum_ignores_a_newer_major() -> None:
    """A newer major never moves the floor automatically, but it is named."""
    requirement = pins.parse_requirement("modbus-connection>=9.0.0")

    finding = pins.evaluate(requirement, _payload("9.0.0", "10.0.0"))

    assert finding.status == "current"
    assert not finding.is_stale
    assert "newer major 10.0.0" in finding.detail


def test_ha_owned_minimum_current_when_floor_matches_newest() -> None:
    # Deliberately not the version the manifest pins: this file must not read
    # as a document that states the current pins.
    requirement = pins.parse_requirement("tmodbus[async-serial]>=0.4.9")

    finding = pins.evaluate(requirement, _payload("0.4.8", "0.4.9"))

    assert finding.status == "current"


def test_ha_owned_minimum_update_rewrites_manifest_and_documents(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(pins, "PIN_DOCUMENTS", ("docs/pins.md",))
    manifest = _write(
        tmp_path,
        "custom_components/idm_heatpump/manifest.json",
        '{\n  "requirements": ["modbus-connection>=9.0.0"]\n}\n',
    )
    document = _write(tmp_path, "docs/pins.md", "runtime `modbus-connection>=9.0.0`\n")

    changed = pins.apply_update(pins.parse_requirement("modbus-connection>=9.0.0"), "9.1.0", root=tmp_path)

    assert json.loads(manifest.read_text(encoding="utf-8"))["requirements"] == ["modbus-connection>=9.1.0"]
    assert document.read_text(encoding="utf-8") == "runtime `modbus-connection>=9.1.0`\n"
    assert "custom_components/idm_heatpump/manifest.json" in changed[0]
    assert "docs/pins.md" in changed


def test_the_shipped_transport_requirements_are_ha_owned_minimums() -> None:
    """The manifest must not exact-pin the packages Home Assistant owns."""
    requirements = {requirement.name: requirement for requirement in pins.manifest_requirements()}

    for name in pins.HA_OWNED:
        assert requirements[name].is_ha_owned_minimum, (
            f"{name} must be stated as a '>=' minimum: hassfest rejects exact pins of "
            "packages Home Assistant depends on"
        )
    assert requirements["idm-heatpump-api"].pinned_version is not None


def test_transport_update_keeps_dated_contributor_example(tmp_path, monkeypatch) -> None:
    old_version, new_version = "4.12.4", "4.12.7"
    requirement = f"modbus-connection>={old_version}"
    historical = next(
        line for line in (ROOT / "AGENTS.md").read_text(encoding="utf-8").splitlines() if "2026-10-09:" in line
    )
    _write(tmp_path, "AGENTS.md", f"Current: `{requirement}`\n" + historical + "\n")
    _write(tmp_path, "custom_components/idm_heatpump/manifest.json", json.dumps({"requirements": [requirement]}))
    monkeypatch.setattr(pins, "PIN_DOCUMENTS", ("AGENTS.md",))
    pins.apply_update(pins.parse_requirement(requirement), new_version, root=tmp_path)
    updated = (tmp_path / "AGENTS.md").read_text(encoding="utf-8")
    assert f"Current: `modbus-connection>={new_version}`" in updated
    assert historical in updated


def test_transport_ceilings_respect_both_supported_ha_versions(tmp_path, monkeypatch) -> None:
    _write(tmp_path, "hacs.json", json.dumps({"homeassistant": "2026.11.0"}))
    monkeypatch.setattr(pins, "ROOT", tmp_path)
    monkeypatch.setattr(pins, "fetch_project", lambda name: _payload("2026.11.0", "2026.11.3", "2026.12.0b1"))
    releases = {
        "2026.11.0": ["modbus-connection[tmodbus]==4.12.7", "tmodbus==1.1.1"],
        "2026.11.3": ["modbus-connection[tmodbus]==4.12.8", "tmodbus==1.1.0"],
    }

    def fetch_manifest(url, *, timeout):
        tag = url.split("/core/")[1].split("/")[0]
        return io.BytesIO(json.dumps({"requirements": releases[tag]}).encode())

    monkeypatch.setattr(pins.urllib.request, "urlopen", fetch_manifest)
    assert pins.homeassistant_pins() == {"modbus-connection": pins.Version("4.12.7"), "tmodbus": pins.Version("1.1.0")}


def test_transport_floor_update_stops_if_ha_pins_are_unavailable(monkeypatch) -> None:
    def unavailable():
        raise TimeoutError

    monkeypatch.setattr(pins, "homeassistant_pins", unavailable)
    assert pins.main([]) == 1
    assert pins.main(["--update"]) == 1
    assert pins.main(["--warn-only"]) == 0


def test_ha_owned_floor_held_below_home_assistants_own_pin() -> None:
    """Upstream ahead of HA's own pin never marks the floor stale.

    Field case 2026-10-09: modbus-connection 4.12.4 shipped on PyPI while
    Home Assistant's core modbus integration still exact-pins 4.12.3 — a
    floor above that cannot be installed next to HA and hassfest rejects
    it, so 4.12.3 is the ceiling, not a stale floor.
    """
    requirement = pins.parse_requirement("modbus-connection>=9.0.0")

    finding = pins.evaluate(requirement, _payload("9.0.0", "9.1.0"), ha_pin=pins.Version("9.0.0"))

    assert finding.status == "current"
    assert not finding.is_stale
    assert "Home Assistant's own pin 9.0.0" in finding.detail


def test_ha_owned_floor_follows_home_assistants_pin_upward() -> None:
    """A new upstream release only moves the floor as far as HA's own pin."""
    requirement = pins.parse_requirement("modbus-connection>=9.0.0")

    finding = pins.evaluate(requirement, _payload("9.0.0", "9.2.0"), ha_pin=pins.Version("9.1.0"))

    assert finding.status == "stale"
    assert finding.latest == "9.1.0"


def test_ha_owned_floor_above_home_assistants_pin_is_lowered() -> None:
    """A floor above HA's own pin cannot install next to HA — it must come down."""
    requirement = pins.parse_requirement("modbus-connection>=9.2.0")

    finding = pins.evaluate(requirement, _payload("9.2.0", "9.2.0"), ha_pin=pins.Version("9.1.0"))

    assert finding.status == "stale"
    assert finding.latest == "9.1.0"


def test_pins_from_requires_dist_parses_extras_and_skips_soft_specifiers() -> None:
    """The HA core modbus manifest pins with an extra: modbus-connection[tmodbus]==X."""
    parsed = pins.pins_from_requires_dist(
        [
            "modbus-connection[tmodbus]==4.12.3",
            "tmodbus==0.6.2",
            "pymodbus==3.13.1",
            "foo>=1.0",
            "bar==2.0 ; python_version < '3.10'",
        ]
    )

    assert parsed == {
        "modbus-connection": pins.Version("4.12.3"),
        "tmodbus": pins.Version("0.6.2"),
        "pymodbus": pins.Version("3.13.1"),
    }
