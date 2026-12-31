"""Exercise the explicit patch-release guard without network or device writes."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("auto_patch_release", ROOT / "scripts/auto_patch_release.py")
assert SPEC and SPEC.loader
GUARD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(GUARD)
HEAD = "a" * 40
PREVIOUS = "b" * 40
REPO = "Xerolux/idm-heatpump-hass"


class FakeGithub:
    def __init__(self) -> None:
        self.head = HEAD
        self.previous = "v0.44.6"
        self.tags = {self.previous: PREVIOUS}
        self.existing = False
        self.ok = True
        self.reserved: list[tuple[str, str]] = []

    def main_sha(self) -> str:
        return self.head

    def tag_sha(self, tag: str) -> str | None:
        return self.tags.get(tag)

    def release_exists(self, tag: str) -> bool:
        return self.existing

    def latest_stable(self) -> str:
        return self.previous

    def checks(self, sha: str) -> tuple[bool, str]:
        assert sha == HEAD
        return self.ok, "checks passed" if self.ok else "check incomplete"

    def reserve(self, tag: str, sha: str) -> None:
        assert tag not in self.tags
        self.reserved.append((tag, sha))
        self.tags[tag] = sha


def event(**overrides: Any) -> dict[str, Any]:
    return {
        "workflow_run": {
            "head_branch": "main",
            "head_repository": {"full_name": REPO},
            "head_sha": HEAD,
            "event": "push",
            "status": "completed",
            "conclusion": "success",
            "name": "CI",
            **overrides,
        }
    }


@pytest.fixture
def candidate(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> FakeGithub:
    monkeypatch.chdir(tmp_path)
    for path in (GUARD.INTENT, GUARD.MANIFEST, Path("docs/release-evidence/0.44.7.md")):
        path.parent.mkdir(parents=True, exist_ok=True)
    GUARD.INTENT.write_text('{"version":"0.44.7"}')
    GUARD.MANIFEST.write_text('{"version":"0.44.7"}')
    Path("docs/release-evidence/0.44.7.md").write_text("Verified patch evidence")
    Path("docs/CHANGELOG.md").write_text("## [0.44.7]\n\n- Fix")

    def git(*args: str) -> str:
        if args[0] == "diff":
            return str(GUARD.INTENT)
        if args[0] == "tag":
            return "v0.44.6"
        if args[0] == "merge-base":
            return PREVIOUS
        if args[0] == "rev-parse":
            return HEAD
        raise AssertionError(args)

    monkeypatch.setattr(GUARD, "git", git)
    return FakeGithub()


def test_fresh_patch_intent_is_eligible(candidate: FakeGithub) -> None:
    assert GUARD.candidate(candidate, event(), HEAD) == ("v0.44.7", "checks passed")


@pytest.mark.parametrize(
    "overrides",
    [
        {"head_repository": {"full_name": "someone/fork"}},
        {"head_branch": "feature"},
        {"event": "pull_request"},
        {"conclusion": "failure"},
        {"status": "in_progress"},
        {"head_sha": PREVIOUS},
        {"name": "unknown"},
    ],
)
def test_untrusted_or_failed_event_is_ineligible(candidate: FakeGithub, overrides: dict[str, Any]) -> None:
    assert GUARD.candidate(candidate, event(**overrides), HEAD)[0] is None


def test_missing_or_unchanged_intent_is_inert(candidate: FakeGithub, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(GUARD, "git", lambda *_: "")
    assert GUARD.candidate(candidate, event(), HEAD)[0] is None
    GUARD.INTENT.unlink()
    assert GUARD.candidate(candidate, event(), HEAD)[0] is None


@pytest.mark.parametrize("change", ["main moved", "incomplete CI", "tag exists", "draft exists"])
def test_candidate_is_not_eligible_if_changed(candidate: FakeGithub, change: str) -> None:
    if change == "main moved":
        candidate.head = PREVIOUS
    elif change == "incomplete CI":
        candidate.ok = False
    elif change == "tag exists":
        candidate.tags["v0.44.7"] = HEAD
    else:
        candidate.existing = True
    assert GUARD.candidate(candidate, event(), HEAD)[0] is None


@pytest.mark.parametrize("version", ["0.45.0", "1.44.7", "0.44.8", "0.44.7-beta.1"])
def test_only_next_stable_patch(candidate: FakeGithub, version: str) -> None:
    GUARD.INTENT.write_text(json.dumps({"version": version}))
    GUARD.MANIFEST.write_text(json.dumps({"version": version}))
    Path(f"docs/release-evidence/{version}.md").write_text("Test evidence")
    Path("docs/CHANGELOG.md").write_text(f"## [{version}]\n")
    with pytest.raises(GUARD.ReleaseBlocked):
        GUARD.candidate(candidate, event(), HEAD)


@pytest.mark.parametrize("file", [GUARD.MANIFEST, Path("docs/release-evidence/0.44.7.md"), Path("docs/CHANGELOG.md")])
def test_metadata_blockers(candidate: FakeGithub, file: Path) -> None:
    file.write_text('{"version":"0.44.6"}' if file == GUARD.MANIFEST else "")
    with pytest.raises(GUARD.ReleaseBlocked):
        GUARD.candidate(candidate, event(), HEAD)


def test_prerelease_promotion_and_stale_latest_pointer_are_blocked(
    candidate: FakeGithub, monkeypatch: pytest.MonkeyPatch
) -> None:
    for tags in ("v0.44.6\nv0.44.7-beta.1", "v0.44.6\nv0.44.8"):
        original = GUARD.git
        with monkeypatch.context() as context:
            context.setattr(
                GUARD, "git", lambda *args, tags=tags, original=original: tags if args[0] == "tag" else original(*args)
            )
            with pytest.raises(GUARD.ReleaseBlocked):
                GUARD.candidate(candidate, event(), HEAD)


def test_reservation_rechecks_and_never_retargets(
    candidate: FakeGithub, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    path = tmp_path / "event.json"
    path.write_text(json.dumps(event()))
    for key, value in {
        "GITHUB_REPOSITORY": REPO,
        "GITHUB_EVENT_NAME": "workflow_run",
        "GITHUB_SHA": HEAD,
        "GITHUB_EVENT_PATH": str(path),
        "REQUESTED_TAG": "v0.44.7",
        "EXPECTED_SHA": HEAD,
    }.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(GUARD, "Github", lambda: candidate)
    monkeypatch.setattr(GUARD.sys, "argv", ["auto_patch_release.py", "reserve"])
    candidate.ok = False
    with pytest.raises(GUARD.ReleaseBlocked):
        GUARD.main()
    assert not candidate.reserved
    candidate.ok = True
    GUARD.main()
    assert candidate.reserved == [("v0.44.7", HEAD)]
    with pytest.raises(GUARD.ReleaseBlocked):
        GUARD.main()
    assert len(candidate.reserved) == 1


def test_required_workflows_are_exact_sha_and_latest_attempt() -> None:
    api = object.__new__(GUARD.Github)
    normal = {
        "id": 1,
        "head_sha": HEAD,
        "head_branch": "main",
        "head_repository": {"full_name": REPO},
        "event": "push",
        "status": "completed",
        "conclusion": "success",
    }
    api.request = lambda path: {
        "workflow_runs": [normal, {**normal, "id": 2, "head_sha": PREVIOUS, "conclusion": "failure"}]
    }  # type: ignore[method-assign]
    assert api.checks(HEAD)[0]
    api.request = lambda path: {"workflow_runs": [normal, {**normal, "id": 2, "conclusion": "failure"}]}  # type: ignore[method-assign]
    assert not api.checks(HEAD)[0]
    api.request = lambda path: {"workflow_runs": [] if "security.yml" in path else [normal]}  # type: ignore[method-assign]
    assert not api.checks(HEAD)[0]


def test_workflow_binds_all_jobs_to_authorized_commit_and_limits_token() -> None:
    workflow = (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")
    assert "workflow_run:" in workflow
    assert "github.event.workflow_run.head_repository.full_name == github.repository" in workflow
    assert "ref: ${{" not in workflow
    assert "uses: ./.github/workflows/python-quality.yml" in workflow
    assert "checkout-ref:" not in workflow
    assert 'test "$(git rev-parse HEAD)" = "$EXPECTED_SHA"' in workflow
    assert "target_commitish: ${{ needs.authorize.outputs.sha }}" in workflow
    assert workflow.count("contents: write") == 1
    assert "python3 scripts/auto_patch_release.py reserve" in workflow
    assert "group: release-publish-${{ needs.authorize.outputs.tag }}" in workflow
    assert "overwrite_files: ${{ github.event_name != 'workflow_run' }}" in workflow


def test_event_default_sha_must_match_checkout(
    candidate: FakeGithub, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    event_path = tmp_path / "event.json"
    event_path.write_text(json.dumps(event()), encoding="utf-8")
    out = tmp_path / "outputs"
    for key, value in {
        "GITHUB_REPOSITORY": REPO,
        "GITHUB_EVENT_NAME": "workflow_run",
        "GITHUB_EVENT_PATH": str(event_path),
        "GITHUB_SHA": PREVIOUS,
        "GITHUB_OUTPUT": str(out),
    }.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(GUARD, "Github", lambda: candidate)
    monkeypatch.setattr(GUARD.sys, "argv", ["auto_patch_release.py", "authorize"])
    GUARD.main()
    assert "eligible=false" in out.read_text(encoding="utf-8")
    assert not candidate.reserved


def test_previous_tag_must_be_strict_ancestor(candidate: FakeGithub, monkeypatch: pytest.MonkeyPatch) -> None:
    candidate.tags[candidate.previous] = HEAD
    with pytest.raises(GUARD.ReleaseBlocked):
        GUARD.candidate(candidate, event(), HEAD)
    candidate.tags[candidate.previous] = PREVIOUS
    original = GUARD.git
    monkeypatch.setattr(GUARD, "git", lambda *args: HEAD if args[0] == "merge-base" else original(*args))
    with pytest.raises(GUARD.ReleaseBlocked):
        GUARD.candidate(candidate, event(), HEAD)
