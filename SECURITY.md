# Security Policy

`superboris` is a pair of Claude Code skills. The `graf` runner starts coding agents (since 0.5.5 only
Claude agents: any other agent kind is refused at routing and at launch, `KINDS_PERMISE` in `graf.py`) in herdr tabs and, by default, lets them work **without a
sandbox and without confirmations** (see "De știut înainte de folosire" in the README). Its
security posture is therefore worth stating.

## Supported versions

Only the latest release receives fixes; there are no backports.

## Reporting a vulnerability

**Do not open a public issue.** Report privately to the owner through GitHub (a private security
advisory on this repository, under Security → Report a vulnerability, or a direct message to
[@sergiudanstan](https://github.com/sergiudanstan)). No public e-mail address is published.

Targets, best effort from a single maintainer and not an SLA: acknowledgement within 3 business
days, triage within 10, fix or documented decision within 90 days.

## Scope

In scope: the runner `graf/scripts/graf.py` (secret scanner, sandbox flags, handling of agent
output, the Windows Job Object and process cleanup), the `UserPromptSubmit` hook
`superboris/superboris_hook.py`, `install.sh` (it edits `~/.claude/settings.json`) and `livrare.py`.

Out of scope: the behaviour of the third-party agents themselves, physical access to the machine,
and the documented default of running agents unsandboxed (use `sandbox: true` in the run settings).

## Handling of secrets and data

The runner scans node outputs for secrets, and the briefs carry security rules
(`graf/templates/reguli_securitate.md`). Context sent to analysts reaches models outside the
machine: keep secrets and personal data out of tasks.

CI runs the tests, `pip-audit` on the hash-pinned lock and `zizmor` on the workflows; CodeQL and
OpenSSF Scorecard run on every push to `main`. Actions are pinned to commit SHAs. Releases are published
by `livrare.py`, not by a workflow, so they carry no artifact attestation.
