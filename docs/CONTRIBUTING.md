# Contribution Guidelines

We welcome contributions to this project! Whether it's reporting a bug, submitting a fix, or proposing new features, your contributions are highly appreciated.

## Pull Request Process

1. **Fork the Repository:** Create a fork on your GitHub account.
2. **Create a Branch:** Use a descriptive name (e.g., `fix/issue-123`, `feat/add-new-sensor`).
3. **Make Changes:** Implement your changes, including code modifications and documentation updates.
4. **Lint Your Code:** Run `ruff check` and `ruff format` on your changes.
5. **Test Your Changes:** Ensure all existing tests pass and add new tests for new functionality.
6. **Commit:** Use clear commit messages following [Conventional Commits](https://www.conventionalcommits.org/).
7. **Push & Create PR:** Target the `main` branch with a clear description.

## Language

Write in English: code, comments, documentation, changelog entries, commit
messages and pull request descriptions. German belongs only in `README_de.md`
and in the Home Assistant `de` translations. `python
scripts/check_documentation_language.py` checks the documents, and
`tests/test_documentation_language.py` fails the build on German prose.

## Release Notes Style

The changelog section of a version becomes the release notes verbatim
(`.github/workflows/release.yml` extracts it), and those notes are what
users see in the HACS/Marketplace update dialog. Write them for that reader —
not as an internal audit log:

- Open with one or two sentences of narrative that say *why the release
  matters*, not just what it contains. The release workflow injects the
  sponsorship links and ⭐ star callout below the intro in both automatic
  and curated notes. Keep these links and diagnostic capture requests out
  of new release entries.
- Leave the manual `release_notes` field empty to use the changelog.
  An override must start with the matching version heading, keep the same
  section headings in order and include bullets under each. Invalid overrides
  trigger a warning and fall back to the versioned changelog. A malformed
  changelog stops publication.
- Follow the narrative with `### ⚠️ Upgrade notes`, and keep that block to
  at most five bullets: one-time resets (a model that relearns), counters
  that start fresh with the new version, new options or entities worth
  enabling, and whether rolling back to the previous version is safe. When
  nothing else applies, the rollback bullet alone is a valid block — and
  prerelease sections carry the block too. The upgrade block is the first
  section heading of every release's notes.
- Group the remaining entries under these emoji headers and no others:
  `### ✨ New`, `### 🐛 Bugfixes`, `### 💼 Maintenance`, `### ❤️ Thanks`.
- Lead every bullet with a short bold phrase, then explain in one or two
  sentences — about 60 words at most. Link the issue (`#364`) instead of
  restating the report. Code-level detail (private method names, test
  lists, task handling) goes into one 💼 Maintenance bullet or stays in
  the commit log.
- Credit reporters and contributors by @mention under `### ❤️ Thanks`
  whenever a release was shaped by field data.
- Keep the technical depth, but keep it readable — a user should
  understand the first screen without scrolling.
- `tests/test_changelog_style.py` fails the build when a section newer
  than 0.23.0 opens without the upgrade block, uses a header outside the
  set above, or carries a bullet beyond 60 words. Sections already
  released keep the shape they were published with.
- Section headings inside a version stay `###` so the `## [version]`
  heading keeps its hierarchy; never rename the `## [version] - date`
  headings, the release workflow matches them exactly.
- The support badges, the ⭐ star line, the slogan (*Keeping heat pumps
  local — one register at a time.*) and the `.../Xerolux` signature
  graphic (`docs/images/signature-xerolux.svg`) are appended by the
  release workflow — do not duplicate them in the changelog file. The
  star callout at the top and the star line at the bottom both appear in
  every release body on purpose.

## Coding Style

This project uses [Ruff](https://docs.astral.sh/ruff/) for linting and formatting. Please ensure your code is formatted with Ruff before submitting.

## Bug Reports

Please report bugs by [opening a new issue](../../issues/new?template=bug_report.md) with:

- **Summary:** Brief description of the issue
- **Steps to Reproduce:** Detailed instructions
- **Expected vs. Actual Result**
- **Environment:** HA version, integration version, heat pump model, firmware
- **Logs:** Enable debug logging:
  ```yaml
  logger:
    default: info
    logs:
      custom_components.idm_heatpump: debug
  ```
- **Diagnostics:** Download diagnostics data from the integration page

## License

By contributing, you agree that your contributions will be licensed under the MIT License.
