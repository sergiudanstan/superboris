> Recenzie externă (Codex), adusă din ramura `codex/repository-review` (commit `2235bf8`) la consolidarea din 29.11.2026.
> Stare: constatările 1–3 sunt reparate în v0.2.48 (PR #60); 4–8 sunt reparate în v0.2.59.

# Superboris repository review

Reviewed `main` at `132807100a3ec26d725a924f53a7df37472dedaf`. Scope covered the graph runner, audit and mutation testing, benchmarks, installer, Claude Code plugin, learning hooks and registry, release tooling, CI, and Lean model.

## High priority

1. **Resuming can erase evidence of journal truncation.** The first log append rebuilds the anchor from the journal on disk. The next save replaces the saved anchor. A temporary journal failed validation after truncation and passed after the resume append and save sequence. Validate the saved anchor before any resume writes and preserve it on failure. [Journal writes and anchor persistence](https://github.com/sergiudanstan/superboris/blob/132807100a3ec26d725a924f53a7df37472dedaf/graf/scripts/graf.py#L1250-L1326)
2. **Approval can cover different bytes from those the verification command checked.** The audit checks for a passing gate without matching its iteration or output hashes to approval. A synthetic journal with a valid chain and both mismatches returned `complet: true`. Bind approval to a successful gate for the same attempt and verify that the approved output hashes match. [Audit checks](https://github.com/sergiudanstan/superboris/blob/132807100a3ec26d725a924f53a7df37472dedaf/graf/scripts/audit.py#L205-L228)

## Medium priority

3. **Missing declared deliverables can pass the audit.** Output hashing records files it finds and can read. An audited node declaring `result.txt` returned `complet: true` with the file absent. Check required declarations at approval and record missing or unreadable outputs explicitly. [Output hashing](https://github.com/sergiudanstan/superboris/blob/132807100a3ec26d725a924f53a7df37472dedaf/graf/scripts/audit.py#L102-L111) · [Final checks](https://github.com/sergiudanstan/superboris/blob/132807100a3ec26d725a924f53a7df37472dedaf/graf/scripts/audit.py#L243-L248)
4. **Timeouts can inflate the mutation score.** The verifier returns the same boolean for a timeout and a failing test, and the mutation runner counts both as kills. Preserve and report the timeout outcome separately from confirmed kills. This finding is from code inspection. [Verifier timeout](https://github.com/sergiudanstan/superboris/blob/132807100a3ec26d725a924f53a7df37472dedaf/graf/scripts/graf.py#L2584-L2602) · [Mutation scoring](https://github.com/sergiudanstan/superboris/blob/132807100a3ec26d725a924f53a7df37472dedaf/graf/scripts/verificare.py#L573-L588)
5. **Delivery assumes the PR targets `main`.** Preflight compares against `origin/main`, while the merge command uses the PR's configured base. A PR targeting another branch can pass preflight and be merged there before tagging fails. Check `baseRefName` before marking the PR ready or merging. This finding is from code inspection. [Preflight and merge](https://github.com/sergiudanstan/superboris/blob/132807100a3ec26d725a924f53a7df37472dedaf/livrare.py#L91-L180)
6. **A failed registry append leaves a lesson active on disk.** An injected registry append timeout made `adauga` fail after it wrote the lesson and `MEMORY.md`. The registry contained zero lessons. Make the writes recoverable together so retries reconcile partial state. [Lesson write order](https://github.com/sergiudanstan/superboris/blob/132807100a3ec26d725a924f53a7df37472dedaf/invatare/invatare.py#L604-L630)
7. **Malformed nested settings leave a partial installation.** In a temporary home, `"UserPromptSubmit": [null]` passed preflight. The installer created all three skill links and then crashed before registering the hooks. Validate nested entries and destination paths before creating links. [Preflight and links](https://github.com/sergiudanstan/superboris/blob/132807100a3ec26d725a924f53a7df37472dedaf/install.sh#L37-L67) · [Hook loading](https://github.com/sergiudanstan/superboris/blob/132807100a3ec26d725a924f53a7df37472dedaf/install.sh#L87-L105)

## Low priority

8. **The plugin UI can announce activation when the runtime discards the keyword.** The TypeScript matcher found `superboris` inside `<pasted_content>`, while the Python hook returned no activation for the same input. Add shared fixtures for generated blocks and align the matchers. [TypeScript matcher](https://github.com/sergiudanstan/superboris/blob/132807100a3ec26d725a924f53a7df37472dedaf/superboris/hooks/register.ts#L9-L20) · [Python matcher](https://github.com/sergiudanstan/superboris/blob/132807100a3ec26d725a924f53a7df37472dedaf/superboris/superboris_hook.py#L134-L156)

## Verification

- The full pytest suite on macOS with Python 3.13.9 and CI lockfile dependencies exited 0 with 1,218 passed, 12 skipped, and 1 expected failure.
- Lean 4.36.0 built successfully with `lake build`, and all 26 tests in `tests/test_lean.py` passed locally. GitHub CI skips Lean-dependent tests. [Lean CI scope](https://github.com/sergiudanstan/superboris/blob/132807100a3ec26d725a924f53a7df37472dedaf/lean/README.md#L85-L88)
- Installer syntax, manifest version consistency, and JavaScript syntax checks passed.
- `pip-audit` 2.10.1 reported no known vulnerabilities in the CI lockfile. Offline `zizmor` 1.33.1 reported two low-severity findings for workflow concurrency in pedantic mode.

Live Herdr and model-provider workflows, native Windows installation, and GitHub release publication were outside local verification.
