"""Fail-closed release authorization for an explicitly prepared stable patch.

The automatic path is restricted to successful push checks of this repository's
current main commit. It never trusts a PR payload or downloads PR artifacts.
The existing Release Management workflow owns validation and publication.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

REPOSITORY = "Xerolux/idm-heatpump-hass"
INTENT = Path(".github/release-ready.json")
MANIFEST = Path("custom_components/idm_heatpump/manifest.json")
STABLE = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\Z")
TAG = re.compile(r"v[0-9]+\.[0-9]+\.[0-9]+(-[a-zA-Z0-9.-]+)?\Z")
SHA = re.compile(r"[0-9a-f]{40}\Z")
CHECKS = {
    "ci.yml": "CI",
    "security.yml": "Security",
    "sensitive-data-guard.yml": "Sensitive data guard",
    "pages.yml": "Deploy GitHub Pages",
}


class ReleaseBlocked(RuntimeError):
    """The publisher must not proceed."""


class Github:
    """Use the job-scoped GitHub token only with the official API origin."""

    def __init__(self) -> None:
        self.token = os.environ["GITHUB_TOKEN"]

    def request(self, path: str, data: dict[str, Any] | None = None, *, absent_ok: bool = False) -> Any:
        request = Request(
            f"https://api.github.com/repos/{REPOSITORY}/{path}",
            data=None if data is None else json.dumps(data).encode(),
            headers={
                "Authorization": f"Bearer {self.token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
                "Content-Type": "application/json",
                "User-Agent": "idm-heatpump-release-guard",
            },
        )
        try:
            with urlopen(request, timeout=30) as response:
                return json.load(response)
        except HTTPError as exc:
            if absent_ok and exc.code == 404:
                return None
            raise ReleaseBlocked(f"GitHub API {path.split('?')[0]} returned HTTP {exc.code}") from exc

    def main_sha(self) -> str:
        return self.request("git/ref/heads/main")["object"]["sha"]

    def tag_sha(self, tag: str) -> str | None:
        ref = self.request(f"git/ref/tags/{quote(tag, safe='')}", absent_ok=True)
        if ref is None:
            return None
        obj = ref["object"]
        for _ in range(10):
            if obj["type"] == "commit":
                return obj["sha"]
            if obj["type"] != "tag":
                break
            obj = self.request(f"git/tags/{obj['sha']}")["object"]
        raise ReleaseBlocked("Tag does not resolve to a commit")

    def release_exists(self, tag: str) -> bool:
        # The list includes drafts for this repository's authenticated token.
        for page in range(1, 101):
            releases = self.request(f"releases?per_page=100&page={page}")
            if any(release["tag_name"] == tag for release in releases):
                return True
            if len(releases) < 100:
                return False
        raise ReleaseBlocked("Release listing exceeded the safety limit")

    def latest_stable(self) -> str:
        release = self.request("releases/latest")
        if release["draft"] or release["prerelease"]:
            raise ReleaseBlocked("Latest release is not stable")
        return release["tag_name"]

    def checks(self, sha: str) -> tuple[bool, str]:
        query = urlencode({"head_sha": sha, "branch": "main", "event": "push", "per_page": 100})
        for filename, name in CHECKS.items():
            runs = self.request(f"actions/workflows/{filename}/runs?{query}")["workflow_runs"]
            selected = [
                run
                for run in runs
                if run["head_sha"] == sha
                and run["head_branch"] == "main"
                and run["event"] == "push"
                and (run.get("head_repository") or {}).get("full_name", "").casefold() == REPOSITORY.casefold()
            ]
            if not selected:
                return False, f"{name} has not reported for this commit"
            latest = max(selected, key=lambda run: run["id"])
            if latest["status"] != "completed" or latest["conclusion"] != "success":
                return False, f"{name} is not successful for this commit"
        return True, "All required push workflows succeeded"

    def reserve(self, tag: str, sha: str) -> None:
        # Atomic create, not update. The job token's ref creation does not
        # trigger another push workflow. Never retarget an existing release.
        ref = self.request("git/refs", {"ref": f"refs/tags/{tag}", "sha": sha})
        if ref["object"]["sha"] != sha or ref["ref"] != f"refs/tags/{tag}":
            raise ReleaseBlocked("Created tag did not match the authorized commit")


def git(*args: str) -> str:
    return subprocess.check_output(["git", *args], text=True).strip()


def version_tuple(value: str) -> tuple[int, int, int] | None:
    match = STABLE.fullmatch(value)
    return None if match is None else (int(match[1]), int(match[2]), int(match[3]))


def trusted_event(event: dict[str, Any], sha: str) -> bool:
    run = event.get("workflow_run") or {}
    return (
        run.get("head_branch") == "main"
        and run.get("head_repository", {}).get("full_name", "").casefold() == REPOSITORY.casefold()
        and run.get("event") == "push"
        and run.get("status") == "completed"
        and run.get("conclusion") == "success"
        and run.get("name") in CHECKS.values()
        and run.get("head_sha") == sha
        and SHA.fullmatch(sha) is not None
    )


def candidate(api: Github, event: dict[str, Any], sha: str) -> tuple[str | None, str]:
    """Decide only for the checked-out event commit; no remote side effects."""
    if not trusted_event(event, sha):
        return None, "Not a trusted successful main push check"
    if (
        not INTENT.is_file()
        or str(INTENT) not in git("diff", "--name-only", "HEAD^", "HEAD", "--", str(INTENT)).splitlines()
    ):
        return None, "No freshly committed release intent"
    details = json.loads(INTENT.read_text(encoding="utf-8"))
    if not isinstance(details, dict) or set(details) != {"version"} or not isinstance(details["version"], str):
        raise ReleaseBlocked("Release intent must contain exactly a version string")
    version = details["version"]
    requested = version_tuple(version)
    if requested is None:
        raise ReleaseBlocked("Automatic releases must be stable patch versions")
    tag = f"v{version}"
    if api.main_sha() != sha:
        return None, "The validated commit is no longer main"
    if json.loads(MANIFEST.read_text(encoding="utf-8"))["version"] != version:
        raise ReleaseBlocked("Intent and manifest versions differ")
    evidence = Path("docs/release-evidence") / f"{version}.md"
    if not evidence.is_file() or not evidence.read_text(encoding="utf-8").strip():
        raise ReleaseBlocked("Candidate-specific release evidence is required")
    changelog = Path("docs/CHANGELOG.md").read_text(encoding="utf-8").splitlines()
    if not any(line == f"## [{version}]" or line.startswith(f"## [{version}] ") for line in changelog):
        raise ReleaseBlocked("Candidate changelog heading is required")
    if api.tag_sha(tag) is not None or api.release_exists(tag):
        return None, "Tag or release already exists; use manual recovery if incomplete"
    previous = api.latest_stable()
    previous_version = version_tuple(previous.removeprefix("v")) if previous.startswith("v") else None
    if previous_version is None or requested != (previous_version[0], previous_version[1], previous_version[2] + 1):
        raise ReleaseBlocked("Only the immediate next stable patch may be automatic")
    # Reject promotion of a prerelease, and refuse a stale latest pointer.
    tags = git("tag", "--list", "v*").splitlines()
    stable_tags = [value for t in tags if (value := version_tuple(t.removeprefix("v"))) is not None]
    if not stable_tags or max(stable_tags) != previous_version or any(t.startswith(f"{tag}-") for t in tags):
        raise ReleaseBlocked("Latest stable tag is inconsistent, or a prerelease requires manual review")
    previous_sha = api.tag_sha(previous)
    if not previous_sha or previous_sha == sha or git("merge-base", previous_sha, sha) != previous_sha:
        raise ReleaseBlocked("Latest stable tag is not a strict ancestor of the candidate")
    checks_ok, reason = api.checks(sha)
    return (tag if checks_ok else None), reason


def output(**values: str) -> None:
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as handle:
        for key, value in values.items():
            if "\n" in value or "\r" in value:
                raise ReleaseBlocked("Unsafe workflow output")
            handle.write(f"{key}={value}\n")


def main() -> None:
    command = sys.argv[1]
    if os.environ.get("GITHUB_REPOSITORY", "").casefold() != REPOSITORY.casefold():
        raise ReleaseBlocked("Unexpected repository")
    sha = git("rev-parse", "HEAD")
    if SHA.fullmatch(sha) is None:
        raise ReleaseBlocked("Invalid checkout commit")
    auto = os.environ["GITHUB_EVENT_NAME"] == "workflow_run"
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8")) if auto else {}
    api = Github()
    # The shared quality workflow always uses the event default checkout,
    # never a computed ref. Reject stale workflow_run events if their default
    # SHA differs from the candidate rather than validating a different tree.
    if auto and os.environ.get("GITHUB_SHA") != sha:
        if command == "authorize":
            print("Event default SHA differs from the checked candidate")
            output(eligible="false", sha=sha, tag="")
            return
        raise ReleaseBlocked("Event default SHA differs from the checked candidate")
    if command == "authorize":
        if auto:
            tag, reason = candidate(api, event, sha)
            print(reason)
            output(eligible=str(tag is not None).lower(), sha=sha, tag=tag or "")
        else:
            tag = os.environ["REQUESTED_TAG"]
            if TAG.fullmatch(tag) is None:
                raise ReleaseBlocked("Invalid release tag")
            output(eligible="true", sha=sha, tag=tag)
    elif command == "reserve":
        requested = os.environ["REQUESTED_TAG"]
        expected = os.environ["EXPECTED_SHA"]
        if sha != expected or TAG.fullmatch(requested) is None:
            raise ReleaseBlocked("Publisher checkout/tag differs from authorization")
        if auto:
            tag, reason = candidate(api, event, sha)
            if tag != requested:
                raise ReleaseBlocked(f"Automatic publication no longer eligible: {reason}")
            # Reserve the exact Git object; a concurrent existing tag causes
            # the POST to fail. If publication fails later, recover manually.
            api.reserve(tag, sha)
            if api.main_sha() != sha or api.tag_sha(tag) != sha or api.release_exists(tag):
                raise ReleaseBlocked("Release state or main changed during tag reservation")
        else:
            existing = api.tag_sha(requested)
            if existing is not None and existing != sha:
                raise ReleaseBlocked("Existing release tag resolves to another commit")
            # Preserve draft semantics (no tag is created until publication).
            if existing is None and os.environ.get("RELEASE_DRAFT") != "true":
                api.reserve(requested, sha)
    else:
        raise ReleaseBlocked("Unknown release guard command")


if __name__ == "__main__":
    try:
        main()
    except (ReleaseBlocked, ValueError, KeyError, OSError, subprocess.SubprocessError) as error:
        raise SystemExit(f"Release blocked: {error}") from error
