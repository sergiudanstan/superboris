# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.2.14] - 2026-11-26

### Fixed
- The magic-word hook ignores subagent reports (`<agent-message …>` blocks, closed or not). On 26.11 a
  subagent's review that mentioned the word activated the method and read "fără aprobare" as an option.

## [0.2.13] - 2026-11-26

### Added
- README: "Ce face, pe scurt", "De ce așa" and "Cum decurge o rulare" before the install steps,
  so the front page explains what the method does, why, and the five steps of a run. Docs only.

## [0.2.12] - 2026-11-26

The runner talks to herdr the way the official herdr skill (`herdr --skill`, herdr 0.9.5) says to.
Details and the review rounds: `docs/ANALIZA.md`, section v0.2.12.

### Changed
- agy starts with `herdr agent start --kind agy` like the other agents, no longer as a TUI
  (`pane run` + `send-text`). Its pane runs `unalias agy` first, because a shell alias that wraps agy
  in Python (`agy_click.py`) hides it from herdr's detection.
- A task is sent once, with `agent prompt --wait`, and never resubmitted. `agent_prompt_stalled`
  is logged as `prompt_fara_activitate`. An agent never seen working within 90 s is `tacut` and the
  task is handed over; only an agent seen working gets the single nudge to write its `gata` file.
- Agents herdr recognises are read, queried and interrupted with `agent read --source recent-unwrapped`,
  `agent get` and `agent send-keys`; `agent wait` drops the repeated `--until idle --until done`.
- A screen that keeps moving counts as work, except for an agent that herdr reports idle/done and
  has never been seen working (a startup screen). agy and grok can be idle while working in the background.

### Fixed
- The trust-folder keys (`down` + `enter`) go only to claude; for agy, `down` would move off
  "Yes, I trust this folder". agy's own trust dialog, which herdr reports as `idle`, stops the start.
- A failed `unalias` no longer stops agy from starting, and an `agent_blocked` refusal of the nudge
  no longer aborts the node.

### Unchanged
- How codex starts (the user's decision).

## [0.2.11] - 2026-11-26

No change to the runner, the hook or the skills; this release brings the repository up to the
owner's standard for project hygiene.

### Added
- GitHub Actions CI (`.github/workflows/ci.yml`): the test suite on Python 3.13 (3.14 as a
  non-gating run), a manifest/changelog consistency check, and a `security audit` job
  (`pip-audit` on a hash-pinned lock plus `zizmor` on the workflows).
- Release workflow (`.github/workflows/release.yml`) on `v*` tags: refuses to publish if the tag,
  `superboris/.claude-plugin/plugin.json` or `CHANGELOG.md` disagree, then builds a source archive
  and creates the GitHub release. No build-provenance or SBOM attestation: those are not
  available for private repositories on the GitHub Free plan.
- Monthly grouped Dependabot updates for the CI toolchain and GitHub Actions.
- `.github/requirements-ci.in` / `.lock` (hash-pinned), `.github/scripts/check_versions.py` and a
  test for it (`tests/test_versions.py`).
- `CHANGELOG.md`, `CONTRIBUTING.md` and `SECURITY.md`; README sections on requirements, testing,
  project layout and releases.

### Changed
- Declared version moved from `0.2.10+8` to `0.2.11` (plain SemVer, so the release tag and the
  changelog heading can be matched exactly).

### Fixed
- The verification commands the runner generates (`verifica_analiza`, `valideaza`, and the hint
  given to builders) now start with the interpreter that runs the runner (`sys.executable`)
  instead of whatever `python3` is on `PATH`. With a `python3` that lacks PyYAML, 12 analysis
  tests failed because the analysts' verification step could not import `yaml`.

## Earlier versions

`v0.2.0` through `v0.2.10+8` were tagged on 2026-11-24 before this changelog existed. What changed
and why is recorded in [docs/ANALIZA.md](docs/ANALIZA.md) and in the git history
(`git tag -l`, `git log`).
