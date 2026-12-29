# Release Process

This process covers coordinated releases of `idm-heatpump-api` and the Home
Assistant custom integration.

## Release Order

1. Change the API package when registers, decoding, validation, or model
   detection need to move.
2. Run API CI, package build, type checks, lint, format, security checks, and
   Home Assistant contract tests.
3. Publish the API release.
4. Open an integration PR that pins the exact API version in
   `custom_components/idm_heatpump/manifest.json`.
5. Run integration CI, HACS validation, Hassfest, type checks, lint, format, and
   the release smoke test.
6. Publish the integration release and verify the packed artifact.

## Pre-Release Channel

Use alpha, beta, or release-candidate tags when a change affects:

- model detection;
- unsupported register isolation;
- write-enabled entities or services;
- Home Assistant setup, reload, or migration behavior;
- a new IDM model, firmware family, or controller generation.

Device candidates should use read-only verification first. Write verification
must be limited to documented safe registers.

## API Release Checklist

- `pytest tests/ -v --tb=short --cov=idm_heatpump --cov-report=term-missing --cov-fail-under=75`
- `ruff check idm_heatpump tests`
- `ruff format idm_heatpump tests --check`
- `mypy idm_heatpump`
- `python -m build`
- `twine check dist/*`
- Install the built wheel into a clean virtual environment and import the public
  package root.
- Confirm `pyproject.toml` version and Git tag are identical.
- Confirm release notes are curated and include breaking changes or migration
  steps.

## Integration Release Checklist

- `python scripts/check_dependency_pins.py` — every exactly pinned runtime
  dependency is the newest release on PyPI. The release workflow runs this and
  fails the release when a pin is behind, without an override. For the two
  HA-owned transport libraries, the minimum must fit the core Modbus pins in
  both the earliest supported Home Assistant (from `hacs.json`) and the latest
  stable Home Assistant. Newer installations can resolve their newer transport.
  The daily `dependency-freshness.yml` workflow updates
  every pin, validates the result (ruff, mypy, the suite with the coverage gates
  at the minimum supported Home Assistant, real-HA lifecycle smoke tests, hassfest) and merges it into `main` on
  its own; a major version bump is validated but left open for review.
  A runtime dependency change restarts the soak clock, so it ships through the
  pre-release channel.
- `python scripts/check_documentation_versions.py` — current integration and
  runtime versions in registered documentation must match the manifest. This
  offline check runs in CI, release preparation and Pages deployment. After a
  version bump, run it with `--update` and review the changes. Dependency
  automation also synchronizes these claims before validation. Historical
  release decisions, changelogs and release evidence keep their published
  versions; older installations must use their own tagged manifest.
- `pytest tests/ -v --tb=short --cov=custom_components/idm_heatpump --cov-report=term-missing --cov-fail-under=100`
- `pytest tests/ -q --cov=custom_components.idm_heatpump.config_flow --cov=custom_components.idm_heatpump.config_flow_options --cov=custom_components.idm_heatpump.config_flow_schemas --cov=custom_components.idm_heatpump.config_flow_probe --cov-fail-under=100`
- `pytest tests_ha/ -v --tb=short` against the real minimum supported Home Assistant runtime.
- `ruff check custom_components/idm_heatpump tests tests_ha`
- `ruff format custom_components/idm_heatpump tests tests_ha --check`
- `mypy custom_components/idm_heatpump`
- HACS validation.
- Hassfest validation.
- Cross-repo API contract tests.
- Release smoke test from `docs/RELEASE_SMOKE_TEST.md`.
- Candidate-specific evidence record under `docs/release-evidence/` with a
  maintainer-signed result.
- Unzip the release artifact and verify:
  - `custom_components/idm_heatpump/manifest.json` exists;
  - the manifest version matches the tag;
  - the API dependency pin is exact;
  - the component imports in a clean Python environment.

## Explicit automatic patch releases

Use the existing manual release for prereleases, minor or major releases,
prerelease promotion, runtime dependency changes that require a new soak, or
changes requiring separate maintainer or hardware validation. Automation never
waives these rules. Do not mark an unverified device result or soak as passed.

For a reviewed, narrow stable bugfix that is eligible for publication, prepare
the exact next patch version in the manifest, changelog, versioned documentation
and candidate-specific evidence file. In that **same main commit**, create or
update `.github/release-ready.json` to contain exactly a `version` string
matching the prepared version, for example `{"version": "0.99.1"}` (example
only). This file is the maintainer's explicit release signal. A previous marker
is inert; do not set it for normal development or dependency-update commits.

The Release Management workflow is woken by completed main push CI, Security,
Sensitive data guard and GitHub Pages checks. It only accepts a successful run
from this repository's current main SHA, requires all four latest push checks
for that SHA to be green, checks the exact next stable version and prior tag
ancestry, and refuses duplicate tags/releases or prerelease promotion. The
existing release validation runs from the authorized SHA. Immediately before
publication the gate checks everything again and atomically reserves the tag
at that SHA using the job-scoped GitHub token. The existing ZIP/checksum and
announcement publisher is unchanged apart from exact tag binding. Only this
job receives write permission. No long-lived credential is needed.

If main advances before publication, or a required check is not successful,
no automatic release is published. Prepare/review a fresh release commit
instead; do not move a tag. If publication fails after a tag was reserved,
verify that the tag still points to the authorized SHA, then use the existing
manual release workflow at that exact commit to recover the same version.
Verify the public stable release, tag SHA, ZIP checksum and exact API pin after
publication. Existing manual dispatch and tag-push triggers remain available.

## Stable Candidate Closure

A successful beta workflow is necessary but not sufficient for a stable tag.
Before removing the prerelease suffix:

1. Copy `docs/release-evidence/TEMPLATE.md` for the exact candidate.
2. Complete the clean-Home-Assistant smoke test against the published ZIP, not
   a source checkout.
3. Soak the unchanged candidate for at least seven consecutive 24-hour
   periods. Record observations at publication, around the midpoint, and at
   the end.
4. Restart the soak clock when code, runtime dependencies, packaging,
   config-flow behavior, polling, or write behavior changes. Documentation-only
   and evidence-only corrections do not restart it.
5. During every observation, review new and updated issues for confirmed data
   corruption, reconnect loops, unsafe writes, and setup regressions.
6. Mark the evidence `PASS` and sign it only after the smoke test, soak, and
   separate hardware/community gates all pass.

`PENDING`, `BLOCKED`, a failed required smoke step, or an unjustified `N/A` is
an explicit stable-release blocker.

## Language

**Everything the project publishes about itself is written in English.** That is
a hard rule, not a preference: the changelog, release notes, release evidence,
the wiki, developer notes under `docs/dev/`, issue and pull request templates,
commit messages and pull request descriptions. The repository is developed in a
German-speaking context, so this needs saying — German prose used to leak into
documents the whole world reads.

German stays exactly where it is a product feature:

- `README_de.md`, the localized counterpart of `README.md`;
- the Home Assistant `de` translations (`translations/de.json`, German entity
  and option labels);
- the "Description (DE)" column of the generated register reference, which
  carries IDM's own terminology from the official register documentation.

Released changelog sections are history and stay as they were published; a
released entry records what a version said at the time. The rule applies to the
unreleased entries and to the section of the version the manifest carries — the
text that still becomes release notes.

`python scripts/check_documentation_language.py` reports German prose in every
covered document, and `tests/test_documentation_language.py` fails the build on
it. A new document is covered automatically; an exception has to be declared
explicitly in `EXEMPT_FILES`.

## Changelog Rules

Release notes must be curated by a maintainer. Do not rely only on commit
keywords.

Write them in English, per the language rule above.

Each release should call out:

- user-visible fixes and features;
- hardware or firmware compatibility changes;
- dependency or Home Assistant baseline changes;
- breaking changes and migration steps;
- known limitations and follow-up work.

## Rollback

### API

1. Yank the broken PyPI release only when installing it is actively harmful.
2. Publish a fixed patch release when possible.
3. Update the integration pin to the fixed API version.
4. Document the affected API versions in release notes.

### Integration

1. Mark the GitHub release as pre-release or remove the latest marker if needed.
2. Publish a patch release with a safe API pin and clear notes.
3. Tell HACS/Marketplace users which version to install manually if automatic
   updates have not propagated.
4. Keep the rollback instructions in the release notes until the next stable
   release.
