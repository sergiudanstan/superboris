# Contributing

This is a private, single-maintainer repository. Changes come through a branch and a pull request;
nothing is pushed to `main` directly. Branch protection is not available for private repositories on
the GitHub Free plan, so this rule is kept by the process (`livrare.py` merges only a reviewed PR),
not enforced by GitHub.

**Security problems do not belong in issues or PRs.** Follow [SECURITY.md](SECURITY.md).

## Setup

```bash
python3 -m venv .venv
.venv/bin/pip install --require-hashes -r .github/requirements-ci.lock
PATH="$PWD/.venv/bin:$PATH" python -B -m pytest
```

With uv, no venv is needed: `uv run --no-project --with pytest --with pyyaml python -B -m pytest`.
Otherwise, put the venv first on `PATH`: the runner's verification commands call `python3`, which must be an
interpreter that has PyYAML. Without it, the analysis tests fail with exit code 2.

## Rules

- One branch per change (`<type>/<topic>`), one PR. Never force-push `main`.
- A fix comes with a test that fails before it. `0 changes` does not prove a code path works.
- The version in `superboris/.claude-plugin/plugin.json` moves when run behavior changes, in one
  batch, and that same version is a section in [CHANGELOG.md](CHANGELOG.md). Older notes live in
  [docs/arhiva/CHANGELOG-archive.md](docs/arhiva/CHANGELOG-archive.md). `docs/ANALIZA.md` points at the archive; it is not
  extended on every delivery. `docs/planuri/` holds plans, not measurements.
- No secrets, no files over 100 MB, no MP4 or other binaries in git.
- Run state (`graf/stare_agenti.json`, `graf/echipe.json`, `graf/modele_descoperite.json`) is not committed.
- Workflow actions are pinned to a full commit SHA with the version in a comment.
- Subscriptions only, no new paid APIs (see "Politică" in the README).

## Releases

A release is a PR that bumps `plugin.json` and moves `[Unreleased]` in the changelog to a dated
version. After merge, `python3 livrare.py` (via `/livrare`) tags `vX.Y.Z` on the merge commit.
`release.yml` then checks that the tag, the manifest and the changelog agree and publishes a GitHub
release with a source archive. Tags are never moved or deleted.

While GitHub Actions cannot start on this account (billing), the `CI` and `Release` workflows are
disabled (`gh workflow enable CI && gh workflow enable Release` turns them back on), so
`release.yml` does not run. The release is created by hand with
`gh release create vX.Y.Z <archive> --notes-file <changelog section>`, with the archive that
`livrare.py --zip` wrote (`git archive` of the tag). Every tag from `v0.2.11` on has a release;
the earlier tags have none (see the end of [CHANGELOG.md](CHANGELOG.md)).
