# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

Serves T4, T5, and adaptive routing (`cos.py`) in `docs/DECIZIE.md` (applying the L0/L1/L2 derived-view memory pattern over immutable event logs).

### Added
- **Stdlib SQLite FTS5 + read-only SQL memory index (`graf/scripts/memorie_log.py`)**:
  - `graf.py istoric lista|cauta|citeste|sql|reindex` indexes past `_graf/` runs (`ANALIZA.md`, `retro.md`, `raspunsuri/*.md`, `audit.md`, `mesaje.jsonl`, `evenimente.jsonl`, `REZUMAT.md`, `negative.jsonl`, `biblioteca.json`) into a rebuildable derived cache outside the repo (`~/.claude/superboris/memorie.db` / `SUPERBORIS_MEMORIE_DB`). Supports diacritic-normalized FTS5 (`unicode61 remove_diacritics 2`), punctuation-safe query fallback, strict read-only SQL (`mode=ro`, `PRAGMA query_only`, read-only authorizer, VM step cap), secret/PII filtering at index and read time, symlink/path-traversal refusal, and in-memory per-project SQL isolation (`--proiect`).
  - `graf.py jurnal descrie|cauta|citeste|sql <graf.yaml>` queries the current run's full `evenimente.jsonl`, `raspunsuri/*.md`, and `mesaje.jsonl` strictly in-memory (zero disk writes inside `_graf/`), letting the Meta-Agent inspect beyond its inline 40-event tail.
- **Lossless raw experience & L1/L2 inspection in `graf/scripts/cos.py`**: companion `experience_log` + `experience_fts` tables preserve `raw_task`, `run_dir`, `jurnal_hash`, and `failure_cause` without altering the 9-column `experience` table; new `graf.py cos cauta` and `inspect` commands plus L1/L2 scent fallback on planner briefs when L0 routing abstains.
- **L2 FTS5 search and L0 cache audit in `invatare/invatare.py`**: `invatare.py cauta "<query>" [--toate]` searches full lesson text, violation evidence, mechanisms, and retired lessons in `registru.jsonl`; `invatare.py l0` measures hot-cache token footprint and lists level >= 2 redundant / efficient eviction candidates.

### Changed
- **Higher-scent L1 negative and episodic memory (`graf/scripts/competente.py`)**: `reflectie()` and `episoade()` filter cascaded `blocat_amonte` noise when root failures exist (summarized in `blocati_aval`), `invata()` extracts concrete system-critic (`_sistem*.md`) objections or `audit.json` problems with L2 file pointers (`sursa`) instead of generic rejection strings, and analyst/planner/Meta-Agent templates expose bounded read-only L2 query commands.
- **Decision sheet (`docs/DECIZIE.md`)**: added L1/L2 FTS5/SQL ablation path under YES and explicitly placed background LLM "dreaming" prose-wiki daemons under NO for frontier models.

## [0.8.6] - 2026-12-06

Serves T5 in `docs/DECIZIE.md`; observed during the live FabKit M1 run.

### Fixed
- Read Codex's time-only quota reset from the continuation line of the terminal message, instead of keeping an older time or using the default delay.
- Ask generated plans that require direct observation to check primary evidence and prove the same gate rejects a well-formed report with no evidence. The runner still executes the gate supplied by the plan.

## [0.8.5] - 2026-12-06

Serves T5 in `docs/DECIZIE.md`. Seen live on 05.12.2026 (II.2 justification run): the gate passed with
`uv run --with pymupdf==2.2`, but the formal property test running the same command failed, so the node was
rejected for an environment fault, not for its work.

### Fixed
- **Property tests run in the gate's environment.** `verificare.formal` started them with the runner's own
  `os.environ`, so a `uv run` inside a property found the runner's ephemeral venv (Python 3.15, no wheels for the
  package) through `VIRTUAL_ENV` and `PATH`. They now get `mediu_fara_venv()`, like the gate; the runner itself is
  still called by absolute path. Test: `test_proprietatile_ruleaza_fara_venv_ul_runnerului`.

## [0.8.4] - 2026-12-05

Serves T5 in `docs/DECIZIE.md`: the documented stop (`kill -TERM`, `graf/SKILL.md` step 2) left work running after
the runner died. Seen live on 05.12.2026 with `superboris-claude-rex`: two orphaned Opus xhigh planners kept writing
into abandoned run folders and consuming quota. Tests in `graf/tests/test_oprire_semnal.py`; before the fix the
signal killed the whole pytest process (exit 143).

### Added
- An optional Bend model of the six node states, explicitly approved by the user on 2026-12-05
  (`docs/DECIZIE.md`, YES list). Root `LAWS.bend` fixes the transition matrix, restart, identity and allowed
  approval/coordination predecessors; `PROOF.bend` proves all five laws. The transition table is generated from
  Python, all 36 pairs are compared with `Rulare.trece`, and five mutations must break the proof gate, including a faulty row builder masking a predicate error. A direct
  matrix certificate checks `permis` independently of that builder. Independent
  vector calculations use parallel calls. The Python runner and existing Lean models are unchanged; proofs are
  about the Bend model, not the Python implementation. See `bend/README.md` for the pre-commit gate and the
  optional BendTT kernel check.

### Fixed
- **SIGTERM/SIGHUP now run the cleanup.** Python's default action ended the process without `finally`, so
  `TransportRex.finish()` never closed the Rex blocks and the agents in them kept working. `run()` now turns the
  signal into `SystemExit(128 + n)` (main thread only; SIGINT stays with `trap '' INT`), ignores a second signal
  during cleanup and restores the previous handlers.
- **Herdr tabs are closed on a signal too.** The tabs of running nodes and busy team tabs are closed; idle team tabs
  stay for the resume. `inchide_transport` removes a closed tab from `deschise` under the lock, so a reused herdr
  tab id is never closed by mistake.
- **A stopped run no longer holds the dispatcher guard.** The runner writes `oprit: {semnal, t}` to `stare.json`
  (not `final`, which bench, competences and the basket read as the end of a run); `garda.activa` skips it and
  `run()` clears it on resume.
- **One Rex transport per run, even with parallel nodes.** The lazy `rex` property had no lock: two nodes starting
  in the same second (seen live on 05.12.2026, `text_f1` and `text_f2`) each built a `TransportRex`, the second
  replaced the first, and the turn reserved in the lost one failed with `KeyError` at `send`.
- **No `/clear` turn on Rex.** Between tasks the runner sent `/clear` through the Rex transport, which started it as
  a new `claude --print` turn, and the brief sent right after failed with `tura Rex încă lucrează` (seen live on
  05.12.2026 when `integrare` was retried). On Rex every turn is a fresh process, so the tab is closed instead and
  the next task gets a new one.
- **Event `_graf: oprit_semnal`** with `agenti_inchisi` and `neinchise`; agents left open become an audit warning.

## [0.8.3] - 2026-12-04

Serves T5 in `docs/DECIZIE.md`: findings of the independent 100-scenario gate audit of 0.8.2 (`7faa81b`: 92 pass,
8 fail) and of a Codex review of 0.8.0..0.8.2. Each fix comes with a test that failed on 0.8.2
(`graf/tests/test_poarta_083.py`, `test_herdr_env.py`, `test_date_personale.py`); the audit's own cases now give
98 pass, 2 fail (the two policy gaps below).

### Fixed
- **A missing declared output no longer passes the gate (audit 03E06).** A green gate that never looked at a file
  named in `iesiri` approved the node and released its dependents; only the final audit noticed. The runner now
  applies the audit's rule (`audit.iesiri_numite`) right after the gate, after a metric round and after the
  post-gate re-check: a missing named output is a failed gate, with the files listed in the feedback.
- **A repeated dependency is rejected (audit 01G10).** `depinde_de: [a, a, c]` counted `a` twice toward `cvorum`, so
  a node could start with one approved parent of two. `verifica_graf` refuses it, for `valideaza`, `run`/`resume`,
  planner fragments and Meta changes. `run` and `resume` now check the YAML graph before creating any folder, so a
  structural error is `INVALID:` with nothing written, as with `valideaza`.
- **A file deleted by the builder outside `iesiri` is caught (audit 07S04).** The strict-output scanner only walked
  files still on disk. With `iesiri_stricte`, the files present at node start that are gone before the gate join the
  out-of-contract list, and the existing attribution rule decides (no rejection when another node shared the folder).
  A file removed by the gate command itself is not the builder's.
- **Explicit invalid values are no longer replaced by the default (audit 02C10).** `canal`, `observare` and `transport`
  fell back to the environment or default for any false-like value (`[]`, `""`, `false`); only a missing key (or
  `null`) does now. `workspace` must be non-empty text: `workspace: true` passed the start-up check and `resume`
  then cleared `_graf/wt/` (Codex review).
- **Budgets beyond the float range are invalid, not a crash (audit 02C08/02C09).** `max_apeluri` or
  `max_minute_agent` of `10**400` raised `OverflowError` from `run` and `resume`; all three commands now answer
  `INVALID: rulare.<key>:`.
- **`auto` and `analiza` check the herdr pane first (Codex review).** `auto` overwrote `_graf/graf.yaml` and
  `analiza` wrote its graph before `run` refused outside herdr; both now refuse first, with nothing written.
- **Personal data next to a hash (Codex review).** Hashes are blanked on the raw text, before normalization removes
  invisible characters: a phone or CNP separated from a hex run by a zero-width space was merged into the "hash" and
  missed. A hex run that starts with a digit right after `digit/`, `digit-` or `digit.` continues the number and is
  not blanked, so `0722123456/2026<hex>` is again not a phone, as before 0.8.2. 0 false hits in 200,000 sha256.
  Known limit, the other way: a hash that starts with a digit right after `digit-` (`2026-12-04-<sha256>`) is not
  blanked, so a phone- or CNP-like run inside it can still be reported (a false positive, never a miss).
- The Lean model of the personal-data guard now covers the hash blanking (`faraHashuri`), with differential vectors.

### Not changed (policy, per the audit)
- A pre-existing output that already satisfies the gate is accepted without a new write (03E08); a non-text `brief`
  is rendered as text (01G09).

## [0.8.2] - 2026-12-04

Serves T5 in `docs/DECIZIE.md`: the personal-data detectors must not refuse a run, or flag a deliverable, for a hash.

### Fixed
- A full hex hash (32 or more hex characters as a whole token: MD5, SHA-1, SHA-256) is no longer read as a phone
  number **or a CNP** anywhere in the text. 0.8.0 blanked a SHA-256 only on a `jurnal:` / `audit_sha:` / `sha256:`
  line and only for the phone pattern; in 200,000 sha256 values, `audit.gdpr` still flagged 141 phones and 9 CNPs in a
  journal-style line (`"h": "<hash>"`), 9 CNPs in the provenance line itself, and `graf.date_personale` 23 phones and
  5 CNPs for a hash written inline (a refused task or competence). Now 0 in all three, also with `0x` or `id_` glued
  in front, and a real phone or CNP separated from a hash is still caught. `audit.fara_hash_metadate` became `audit.fara_hashuri`; the blanking keeps offsets, so
  reported line numbers are unchanged. Supersedes the regex approach of the closed PR #111.
- Known limit: a short hash (7–12 characters) that is ten digits starting `07` / `0[2378]` still reads as a phone.
- Known limit: a phone or CNP glued with no separator to a run of hex letters that makes 32+ hex characters is read
  as a hash and not reported.

## [0.8.1] - 2026-12-04

### Fixed
- `run` and `resume` check the herdr pane and workspace before any disk effect: a refused start no longer archives
  planner fragments and messages or deletes `_graf/wt/` (audit finding).
- `valideaza`, `run` and `resume` share one configuration check (`configuratie_rulare`), so a value one command rejects
  is rejected by all three. `aprobare`, `max_taburi` and `revizie_plan` are now type-checked: `max_taburi: 0` used to
  be accepted and left the runner waiting forever for a free slot; `max_minute_agent` rejects infinity.

## [0.8.0] - 2026-12-04

### Added
- Metric nodes (from the supergem skill): `metrica: {comanda, directie, runde, stagnare, prag}`. After the gate passes,
  the metric command prints `metric: <number>`; strictly better rounds keep the outputs as the best variant in
  `_graf/metrica/<node>/`, any other round restores them, with no critic, no escalation and no `max_iter` spent
  between rounds. The critic judges the best variant at the end, and a critic-requested change that lowers the metric
  is reverted. Events: `metrica_runda`, `metrica_gata`, `metrica_dupa_gata`. Meta cannot rewrite `metrica`, and a new
  node with it needs approval; `valideaza` rejects an invalid configuration (it needs `verificare` and `iesiri`).
  The program the metric command runs cannot be a node output; other files it names are copied at the first round
  and restored, with the round discarded, if the builder touches them (`metrica_evaluator_atins`). State is
  written atomically, a changed node definition restarts the rounds, and plan snapshots and diffs show `metrica`.
- Plan rule for numeric deliverables: the gate recomputes key values independently from a claims file and checks
  control cases kept outside the node's outputs.
- Critic rule: global claims (complete, all, every, verified) need a check that covers them, and human-facing
  deliverables state their limits.

## [0.7.14] - 2026-12-04

### Changed
- Consolidate the validation, Windows hook, path-planning and handoff work on top of 0.7.13. Planner fragments are
  applied from the parsed nodes that passed validation, and each critic records the same pre-review output snapshot.
- Handoffs show declared deliverables first. CLI and YAML names and the audit format are unchanged.
- Inline-code checks reuse masked source text and avoid reparsing bare Python names; detection policy is unchanged.
- Single-deliverable mode no longer suppresses plan review on graphs with more than two product nodes.

### Fixed
- PreToolUse hooks use a bounded file lock and UTF-8 streams on Windows and recognize Git Bash drive paths.
- The installer no longer falls back from uv because a successful probe closed stdin early.
- Wait for a complete line in the completion marker, not merely for the file to exist.
- Tests use the runner in this repository. Complete SHA-256 values in provenance fields no longer trigger phone
  false positives. Telephone matching elsewhere is unchanged.
- Allow a bounded retry for an exhausted routing chain and for a failed mutant copy. Missing approved
  files still fail the audit; a later node's output declaration is not evidence that it removed them.
- Attribute gate-generated artifacts from a before/after snapshot, not from comparisons of wall-clock timestamps
  alone. Preserve builder writes in the report even if the gate also modified those files.

- On resume, an approved node with changed or unverifiable declared inputs is revalidated; downstream approvals
  are kept only when their evidence still matches.
- Node critic verdicts are bound to the output hashes checked. Changed outputs cannot inherit the old verdict.
- A required contract changed too late for automatic revalidation makes the audit incomplete. Resume revalidates
  the consumer and its downstream nodes.

## [0.7.13] - 2026-12-03

### Added
- Planning rule "contract first" in `graf/SKILL.md`: when parallel nodes must fit on an interface (API schema,
  types, function signatures, a shared file format), Claude commits it to the base before the run, or gives it to a
  small `mecanic` node (with the file in its `iesiri`) the others depend on; the interface file is in `intrari` and
  `protejat` of the parallel nodes. This rule does not change the runner.

### Fixed
- `rulare.transport: orch`: the first task of a team tab was lost on every bench run. After the trust-folder dialog
  (and, in rarer cases, right after `agent.wait` returned `idle`), Claude was still drawing its UI, so the task text
  went to PowerShell and the agent sat idle until it was handed over as `tacut` after ~95 s. An agent now counts as
  started only once its `❯` input box is on screen, as the CLI's `agent start` waits for `interactive_ready`; without
  it in 60 s the start fails and the node is handed over. Live, `calc_py` on orch: 4.6 min with 0 handovers, against
  6.3 and 12.3 min with 1 handover each before.

### Added
- Bench strategy `orch` (`{"transport": "orch"}`): `graf.py bench experiment --a lant --b orch` compares the two
  transports on the same tasks (step 6).

### Added
- `rulare.transport: orch` with `observare: mqtt`, step 4: each agent's live state (from the herdr events of step 3)
  is published retained on `superboris/v1/run/<rulare>/agent/<nod>` (`{nod, agent, stare, t}`), and on the way out of
  the wait as `terminat` with the result, so a late subscriber never sees a finished agent as `working`. It is not under
  `ev/` (those messages are journal rows with `seq`, and `urmareste` would count an extra one as a gap) and not in the
  journal, which keeps decisions, not status polls. Live: `working` then `terminat`/`gata` for both nodes of the
  two-node probe, journal chain whole (24 rows).

### Fixed
- The vector memory cache keyed vectors by the text alone, so after a change of `SUPERBORIS_EMBED` it kept returning
  the old model's vectors. The key is now `sha1(model␟document␟text)` in an `embed_cache(key, vec)` table, the same
  as orch's `store.py` (step 5 of orch as the transport layer), so `SUPERBORIS_VECTOR_DB=~/.orch/state.db` shares the
  embeddings with orch. The old `vectori` table is reused only for `nomic-embed-text`, the model it was written with,
  and copied into the new table as it is read. Live: with Ollama unreachable, superboris scored a pair from vectors
  written by orch's `Store`, with the same score (0.149) as when it embedded them itself.

### Added
- `rulare.transport: orch`, step 3: while an agent works, its state comes from herdr events
  (`pane.agent_status_changed`, one subscription per wait, `transport_orch.Urmaritor`), not from an `agent get` every
  5 s. A state change wakes the wait at once; while the events say `working`, herdr is not asked, except for a direct
  check every 30 s, because herdr sends nothing when a pane closes. The subscription is closed on every way out of
  the wait. Worked time now counts the seconds actually slept, since an event can shorten a round. Live: a tab closed
  by hand mid-turn was seen in 4 s and handed over as `inchis`.

### Added
- `rulare.transport: orch` (or `SUPERBORIS_TRANSPORT=orch`), step 2 of orch as the transport layer: Claude agents
  start through herdr's socket API (`graf/scripts/transport_orch.py` on the copied orch client). The tab gets
  `INVATARE_OPRIT` through `tab.create`'s `env` instead of a line typed into the shell plus a 1 s wait; `agent.start`
  returns at once (`launch_pending`), so the state is awaited explicitly; the trust-folder dialog is accepted as on the
  CLI path, any other start dialog closes the tab and hands over. Prompt, wait and close stay on the CLI for now.
  The `start` event of a freshly started tab records `pornire_sec` and `transport` (both transports). Default: `herdr`.
  Live, two Haiku nodes: start 9.9 s on orch vs 11.4 s on the CLI.

### Added
- `graf/scripts/orch_nucleu/`: a copy of orch's herdr client (named pipe on Windows, Unix socket elsewhere;
  `events.subscribe` with a `close()` that unblocks a reader in another thread). It is step 1 of orch as the transport
  layer under superboris (DA item, decision of 03.12.2026). Nothing calls it yet, so runs do not change.
  `graf/scripts/sincronizeaza_orch.py <repo_orch>` copies it from a clean orch commit and records the commit and a
  line-ending-independent sha256 in `ORIGINE.json`; `graf/tests/test_orch_nucleu.py` fails on any hand edit.
  Live probe: 20 subscriptions opened and closed in 1.2 s, every blocked reader released, no extra threads.

### Fixed
- A task prompt that `herdr agent prompt --wait` left unsent in the agent's `❯` input box (`agent_prompt_stalled`,
  seen live on 03.12.2026 with Haiku, Sonnet and Opus) is no longer handed over as a "silent" agent after ~100 s.
  As the official herdr skill asks, the runner reads the screen first: text still in the input box gets one Enter,
  right after the stall or, when the text shows up later, during the wait (`prompt_enter_retrimis`, with
  `cand: asteptare`). The prompt is never re-sent. On the two-node MQTT probe both nodes now start on the first
  try (75 s instead of 3 min) and exchange their messages in the same second.

## [0.7.12] - 2026-12-03

Serves the new DA item in `docs/DECIZIE.md` (the user's decision of 03.12.2026, after
`mqtt-ai-agent-orchestration.md`): "MQTT transports events, the journal keeps the truth".

### Added

- **Live observation over MQTT (`rulare.observare: mqtt`, or `SUPERBORIS_OBSERVARE=mqtt`; off by default).**
  Every row of `_graf/log/evenimente.jsonl` is published after it is written to disk (outbox pattern), under the
  same lock, so the broker sees the journal's order:
  - `superboris/v1/run/<rulare>/ev/<nod>/<ev>`: `{seq, rand}`, the exact line, QoS 1, not retained;
  - `nod/<nid>/stare`: each node's state, retained, published from `trece`;
  - `runner`: retained `online` at start and `offline` on exit, with a Last Will `offline` for a crash.
  Without a broker, or when it goes down mid-run, the run is unchanged; paho reconnects on its own.
- `graf.py urmareste <graf.yaml> [--durata N]`: the run's events live in a terminal, with seq gaps and the `prev`
  hash chain checked on the stream (exit 1 on a gap or a broken chain).
- `docs/observare/node-red-flow.json`: an importable Node-RED flow (core nodes only) with a live page at
  `http://localhost:1880/superboris`: node states, runner presence, the last events and seq gaps.
- **`memorie_folosita` event.** The analysis records what memory found for the task (earlier runs, skills, negative
  memory), with the score, the method (jaccard or vectors), the threshold and what went into the brief. It is
  logged once per memory file, not again on `resume`.
- **Contracts between parallel nodes (`contract_de_la: {<node>: "<what value>"}`).** A node that needs only a small
  value from another (a port, a name, a schema, a function signature), not its files, no longer waits for it with
  `depinde_de`: both start together and the value travels over the channel, which a contract turns on by itself.
  - The briefs say who owes which value and who receives it ("send it early; don't guess it").
  - The consumer is approved only after a message from each producer has arrived and none is unread
    (`contract_nesatisfacut`: back to the same agent, no escalation, since it is not the builder's fault).
  - A value changed after the consumer's approval re-runs the consumer (`contract_schimbat`). If its downstream nodes
    have already started, it stays approved and the audit warns (`contract_schimbat_tarziu`).
  - `valideaza` and graph loading refuse a contract with an ancestor or a descendant, or with a missing node.
  - `proba_canal/proba.py --contract` runs the real probe with a contract instead of `canal: mqtt`.

### Verified

- Real runs on macOS (two Claude agents, `proba_canal/proba.py` with `observare: mqtt`): `VERDICT: TRECE`. This also
  closes the macOS half of the 0.7.9 channel criterion. `urmareste` saw 22 events, 0 seq gaps and 0 chain breaks,
  matching the 22 journal rows. With the broker killed 14 s into a run and restarted 8 s later, the run still
  passed, the chain stayed whole and the runner resumed publishing after reconnecting.
- The contract probe (`--contract`, no `canal: mqtt`): `VERDICT: TRECE` in 35 s, with both contract sections in the
  briefs and no `contract_nesatisfacut`. After the review fixes, the same probe with observation on: `VERDICT: TRECE`
  in 49 s, and `urmareste` saw 22/22 events. The time saved against a serial `depinde_de` plan was not measured.

### Fixed in review (#115)

- A consumer re-run after a changed contract starts with its full iteration budget (`iter=0`); it used to fail at once
  with `max_iter`.
- Gate rounds that only ask the consumer to read its messages no longer spend `max_iter` (up to 3). The consumer waits
  for a producer that is still working instead of burning iterations. A producer that ended without sending fails the
  consumer at once (`contract_esuat`).
- The gate is checked again, under the lock, right before `aprobat`: a value that changed between the gate and the
  approval re-runs the consumer. Mutual contracts stop after 2 re-runs (`contract_schimbat_tarziu`, in the audit).
- The mirror connects with `connect_async` and keeps rows in order until the broker answers, so a broker started after
  the run, or one that came back, still gets every row. A fresh `run` moves the old mailbox to `_graf/mesaje.vechi/`.
- `mesaj inbox --toate` moves the cursor. `urmareste` and the Node-RED flow ignore QoS 1 redeliveries instead of
  counting them as gaps.

## [0.7.10] - 2026-12-03

### Fixed

- `graf.py` would not start through `uv run --script` (macOS and Linux). Its PEP 723 header used
  `; not (...)`, which is not a PEP 508 marker, so uv rejected the whole script with a TOML parse error. The marker
  is now `sys_platform != 'win32' or platform_machine != 'ARM64'`, with the same meaning.
  `tests/test_uv.py` checks that every declared dependency parses as a PEP 508 requirement.

## [0.7.9] - 2026-12-02

Serves the new DA item in `docs/DECIZIE.md` (the user's decision of 02.12.2026, after "Prezentare Orchestrator"):
agents that run at the same time can talk to each other over MQTT.

### Added
- `rulare.canal: mqtt` (or `SUPERBORIS_CANAL=mqtt`): builders that can run at the same time as other nodes (neither
  ancestor nor descendant in the graph) get a "Canal cu nodurile paralele (MQTT)" section in their brief, naming
  those nodes and two commands: `graf.py mesaj trimite <graf.yaml> <de> <catre> "<text>"` and
  `graf.py mesaj inbox <graf.yaml> <nod> [--asteapta N] [--toate]` (exit 3 = no new message). Before, a node learned something
  from another only from its outputs, after approval.
- `graf/scripts/canal.py`: `_graf/mesaje.jsonl` is the mailbox and the log (a message sent before the receiver
  listens is not lost); MQTT (`superboris/v1/msg/<run>/<node>`, QoS 1, broker `SUPERBORIS_MQTT`, default
  `localhost:1883`) wakes a waiting `inbox` live. Without a broker or without `paho-mqtt`, `inbox --asteapta`
  reads the file every second, so a run never depends on the broker. Agents do not write
  `_graf/log/evenimente.jsonl`.
- `rulare.memorie_vectoriala: true` (or `SUPERBORIS_MEMORIE=vectori`): episodic memory, matching skills and the
  negative memory also search by meaning. `graf/scripts/vectori.py` embeds with local Ollama (`nomic-embed-text`),
  caches vectors in SQLite + sqlite-vec (`~/.claude/superboris/vectori.db`, outside the repo) and scores
  `max(Jaccard, (cos - 0.64) / 0.36)`, so existing thresholds keep their meaning. Measured on 02.12.2026: on 4
  related task pairs worded differently, Jaccard gave 0.00–0.09 (never found); cosine 0.70–0.77, unrelated pairs
  0.60–0.65. Small sample: `SUPERBORIS_VECTOR_C0` adjusts the cut. Without Ollama or sqlite-vec, memory stays on
  Jaccard, with one stderr notice.
- `paho-mqtt>=2,<3` and `sqlite-vec>=0.1.6,<0.2` in the PEP 723 header of `graf.py` (sqlite-vec skipped on Windows
  ARM64, which has no wheel; there the cosine is computed in Python on the same cached vectors).
- After the independent review: the mailbox is written under a file lock (on Windows, append is not atomic between
  processes: 1150 of 1200 lines survived without it); `inbox` returns only new messages (per-node cursor in
  `_graf/mesaje.citite/`, `--toate` for the history), so `--asteapta` no longer returns the same old message at once;
  node names with `/`, `+`, `#` are refused (exit 2); any error in the vector memory falls back to Jaccard;
  `memorie_vectoriala: false` also clears an inherited `SUPERBORIS_MEMORIE`; `SUPERBORIS_MQTT=off` skips MQTT (a
  refused connection costs ~2 s on Windows).
- `graf/proba_canal/proba.py`: a real run (Claude agents in herdr) where two parallel nodes exchange a token and an
  ACK over the channel; `VERDICT: TRECE` on Windows on 02.12.2026 (47 s). Instructions for macOS in its README.

### Fixed
- Windows: `stare.json` was written in text mode, so `\n` became `\r\n` on disk while its hash was taken on the `\n`
  text. Every save then saw the state "changed from outside" and the run stopped before the first node
  (`stare_runner_modificata`). Written with `newline=""` now. On Windows the suite went from 769 to 129 failures; the
  remaining ones also fail on `main` and are Windows-only (locks, paths), not touched here.

Both features are off by default: briefs, memory, the bench and existing runs are unchanged.

## [0.7.8] - 2026-12-02

Serves T2 in `docs/DECIZIE.md`: lessons from the A/B test on `delta_py` with 0.7.7 (`~/Downloads/AB_delta_20261202-1339`).
Superboris passed the hidden gate and scored 95 against plan mode's 74 (plan mode failed R5, folding the R6 trap into
the verdict), but took ~141 minutes against ~18. Where the time went, and what changes:

### Changed
- A node approved before (redone after a new definition, a re-run dependency or Meta) starts from the agent that
  approved it, not from the bottom of the chain: the agents below it count as already rejected. In the A/B run,
  `documente` re-climbed Sonnet → Opus on each of five restarts (Sonnet builds, Opus rejects, escalation, Opus
  approves). The skipped agents are kept apart from the rejected ones: they do not appear in the take-over note and
  are not removed from the critics. Known limit: a node approved by a weak builder under a lenient critic restarts at
  that level; the next rejection still escalates.
- The plan-approval fingerprint covers the files named in `verificare` commands that are not node outputs (gate
  scripts such as `_graf/porti/*`). A gate hardened after the proposal was published now makes `resume` republish
  the plan instead of approving it (incident I1 in the A/B run: `resume` started the first node without the human's
  approval). Outputs are excluded by the same glob/folder matching as `iesiri`. Known limits: files a gate script
  reads in turn (helpers, fixtures) and inline `python -c` code are not covered; a proposal published under 0.7.7 and
  not yet approved is republished once at the first `resume`.
- Rules: the planner probes the mutant threshold on the reference with a margin before `run` (an unprobed threshold
  cost four Meta changes, ~1 h) and gates judge every returned value, series interiors included; the builder checks
  inverse functions on the boundary and by round-trip; the formal brief says the property file must reach its end
  (no `sys.exit` on success). From the four rules Meta proposed in the A/B run.

Serves T2 in `docs/DECIZIE.md`. Two lessons from the auditor of the 0.7.6 optimization run
(`~/Downloads/optimizare_repo_2026-12-02/_graf/raspunsuri/_audit.md`).

### Changed
- Approval kept at `resume` (T2): a downstream node of a re-run node still goes back to waiting (a dependency that
  fails still blocks it), but keeps proof of its approval; when its turn comes, the approval is restored without an
  agent if its definition, its own outputs on disk and the approved outputs of its direct dependencies are unchanged
  (`aprobare_pastrata` in the journal, a warning in the audit). Approvals now record `iesiri_aprobate`. In the 0.7.6
  run, `integrare` was redone in full (~8 agent minutes) after its dependency re-approved with identical hashes. An
  explicit re-run (Meta `reia`, a YAML edit) drops the proof. The proof also covers the node's `intrari` (any file it
  reads, not only its dependencies' outputs; recorded as `intrari_aprobate`); a node reading the whole folder (`.`,
  `**`) is never kept. Known limits: a kept node does not re-freeze its formal properties, pass through a Meta
  `mereu` step or count in the agent statistics (its outputs are hash-identical to the approved ones); the hashes
  are computed under the runner lock, only for nodes holding a proof; a node approved during a Meta `coordonare`
  step has no output hashes, so its consumers are redone as before.
- A node's critic is no longer one of its rejected builders while the critic chain has enough other agents for the
  node's critics; otherwise the old choice stands. The `critic` chain gains `claude-opus-high`, which never builds:
  after Sonnet → Opus escalation, Opus high judges instead of the rejected Sonnet (in the 0.7.6 run, Sonnet approved
  Opus's iteration-2 rewrite in 41–100 s on three nodes). If that alternative has no quota at run time, the critic
  falls back to the old choice instead of rejecting the iteration for want of a critic. `claude-opus-high` can now
  be both a node critic and the final auditor (the auditor still excludes only the run's builders): a weaker
  independence of the auditor from the critics, accepted so that the auditor always has an agent.

### Added
- `graf/tests/test_pastrare_consumator.py`, `graf/tests/test_critic_nu_e_builder_respins.py` (both fail on 0.7.6).

## [0.7.6] - 2026-12-02

Serves T2 in `docs/DECIZIE.md` (first builder sooner, less quota per turn); the hermetic suite and the `.lake` fix serve
T2/T4. An optimization batch on the tokens that agents and the dispatcher read on every turn, measured before/after on
9fc0067 and on the batch with `python3 -B docs/masuratori/masoara.py <root> --json` (tokens = characters // 4, as
`graf.py reguli`). Figures, the reference graph and the environment are in `docs/masuratori/optimizare_0.7.6.md`. No
wait constant in `graf.py` changed and no layer was removed; the effect on a live run still needs a `/test-ab`.

### Changed
- Planner rules consolidated (T2): `graf/templates/reguli_planner.md` 1558 → 1395 tokens (−10.5%), the eight
  rules merged into three without dropping a prohibition (checked rule by rule by the node's critic); `graf.py reguli`
  no longer flags it for consolidation.
- Critic rules consolidated (T2): `graf/templates/reguli_critic.md` 1009 → 792 tokens (−21.5%), nine rules into
  seven: the related ones (reference vs contract and geometric pairs; differential tests and the gate's own
  `--autotest`) merged.
- Shorter role briefs (T2): the briefs the runner writes on the reference graph (decision analyst, builder, critic,
  plan critic) 11389 → 10054 tokens in total (−11.7%); per role: analyst 2055 → 1861 (−9.4%), builder 2110 → 1852
  (−12.2%), critic 2632 → 2272 (−13.7%), plan critic 4592 → 4069 (−11.4%). `reguli_securitate.md` is unchanged and in
  every brief.
- Shorter dispatcher context (T2): `graf/SKILL.md` 15746 → 11081 tokens (−29.6%) and `superboris/SKILL.md` 3996 → 3499
  (−12.4%); the reference text moved to `docs/REFERINTA.md`, the planning steps, commands and prohibitions stay.

### Fixed
- `.lake` is a tool cache, not a write outside a node's outputs (T2/T4, commit `b96428a`): on 02.12.2026 the analyst of
  this run was rejected for `repo/lean/.lake/build/**`, written by `lake build` from `tests/test_lean.py`.
  `graf/tests/test_cache_lake.py` fails on 0.7.5.
- The full suite passes inside an agent's environment (T2/T4): a root `conftest.py` drops the inherited
  `INVATARE_OPRIT`, the dispatcher-guard tests start from a neutral folder, and the hook test loads `register.js` from
  a copy with its own CommonJS `package.json` (a `"type": "module"` ancestor made Node read it as ES). The isolation is
  in the tests, not in the guarded code. One full run on 02.12.2026: 3527 tests, 102.0 s.

## [0.7.5] - 2026-12-02

Serves T2 in `docs/DECIZIE.md`. Three defects found by the five-bar end-to-end measurement of 02.12.2026 (0.7.4,
complete route, 74 min, first builder at 9 min).

### Fixed
- Escalation only goes up. The builder penalty (over half of the last attempts rejected) picks the first agent of a
  node; after a rejection only agents above the rejected one on the `agenti.yaml` ladder follow, otherwise the chain is
  exhausted (`lant_epuizat`) and the node goes to Meta. In the five-bar run Sonnet was penalized on `cod`, so Opus
  started and the work Opus had rejected went down to Sonnet.
- Mutation testing is off by default on nodes that render (an `.mp4`, `.mov`, `.webm`, `.mkv`, `.avi`, `.gif`, `.pdf`,
  `.png`, `.jpg`, `.webp` or `.svg` output): mutants there change colours and line widths that tests cannot see, and in
  the five-bar run they rejected the animation with a score of 0.4. The skip is logged as `mutanti_sariti` and shows in
  the audit warnings; `mutanti: true` on the node turns them back on.
- The final auditor always has an agent: `claude-opus-high`, which builds nothing, closes the `judecata` chain. In the
  five-bar run the builders were `claude` and `claude-sonnet`, the whole `judecata` chain, and the `auditor` event
  logged `agent: None`.

## [0.7.4] - 2026-12-02

Serves T2 in `docs/DECIZIE.md`. Requested by the user on 02.12.2026 ("Prompts → Agents → Loops → Graphs → Agents That
Build Agents, all much faster; focus on the plan"). Measured on the five-bar full-route run of 02.12.2026: decision
analysis ~2.5 min plus a critic round (~5 min), the dispatcher's plan ~41 min (gates probed on reference implementations
for every node), the plan critic 1.5 min, then ~4 h 46 min waiting for the user's approval, then 13 min for the first
builder (pinned to Opus).

### Changed
- Approval: under superboris the plan approval is given by Claude after reading the plan (user decision, 02.12.2026);
  "cu aprobarea mea", `--aprobare-manuala` or "with my approval" give it back to the user. The hook reports the approver
  (`aprobator`); superboris writes `rulare.aprobator: claude`. The runner still stops at exit 3 and Claude resumes, but
  the journal logs `aprobare_dispecer` / `meta_aprobata_de_dispecer` (not `aprobare_umana`) and the audit lists them as
  warnings. The delegation also covers the Meta-Agent's changes over the approved plan. "fără aprobare" together with
  "cu aprobarea mea" stops for the user; "without my approval" means no stop.
- Audit warnings for the removed checks: approved nodes without a critic, and a run without a system critic.
- The decision analyst (`an_decizie`) has no critic: the plan that follows reads it critically.
- Full route (`superboris/SKILL.md`, step 3): a ~10-minute plan budget; gates probed on a cheap wrong case, with a
  reference implementation only for the base module; builders not pinned to Opus (the chain starts on Sonnet and
  escalates); `critic: 0` on nodes with a probed gate and one critic on the last node; `critic_final: false`.
- Direct route: one deliverable, up to 2 modules and 45 agent minutes (`PRAG_MODULE_DIRECT`, `PRAG_MINUTE_DIRECT`;
  was 1 module and 30 minutes).

## [0.7.3] - 2026-12-02

Serves T2 in `docs/DECIZIE.md` (time to delivery). The user's correction after PR #100, which went through six rounds
of independent review: one review per delivery is enough.

### Changed
- `/livrare`: a delivery has a single independent review. Its fixes are committed on the branch without a new round,
  and `livrare.py` accepts a review whose `Revizuit: <sha>` is a commit of the branch (an ancestor of HEAD, not of
  `origin/main`), not only the last commit. A second review is optional, for special cases (large fixes, or fixes that
  touch security, permissions or the user's data).

## [0.7.2] - 2026-12-02

Serves T2 in `docs/DECIZIE.md`. The limits of the dispatcher guard left by round 2 of the review of PR #99, and everything found on the way (PR #100).

### Fixed
- Dispatcher guard: abbreviated GNU long options count as the full option when the prefix is unique among the
  command's known long options (`cp --target=src`, `--targ src`, `sed --in-pl`, `sed --expr=…`, `chmod --ref=F`,
  `truncate --si 0`, `touch --da DATE`). Only for the getopt_long commands (cp, mv, ln, install, truncate, sed, touch,
  patch, chmod), not rsync. Before, `cp --target=src /tmp/a` passed and `cp --target=/tmp/d src/a.py` was refused.
- Dispatcher guard: the value of `sed -l N` (`-lN`, `--line-length=N`) is neither a path nor the expression; only
  `-e`/`-f` make every positional a file. `sed -l 80 -i 's/x/y/' /tmp/a` is no longer refused.
- Dispatcher guard: for `chmod`, a dash argument made only of mode characters (`-x`, `-rwx`, `-x,g+w`) is the mode,
  not a flag, so `chmod -x src/a.sh` is now seen as a write.
- Dispatcher guard: newlines separate commands (a `cp` on the second line of a multi-line command was not seen);
  `cd`/`pushd` move the base of relative targets (shell semantics) and `( … )` keeps its own cwd; `bash -c`/`sh -c` and
  heredocs given to a shell are parsed recursively; compound commands (`if … then`, `for … do`, `{ …; }`, `!`) keep the
  next word in command position; the command path is reduced to its name (`/usr/bin/cp` = `cp`); command
  substitutions (`"$(touch f)"`, backticks) are parsed recursively, also inside double quotes.
- Dispatcher guard, inline interpreter code (`python3 -c`, `python3 - <<EOF`, `node -e`, `ruby -e`, `perl -e`,
  `perl -i`): the targets are the literal target arguments of the write calls (`open(p, 'w')`, `write_text`,
  `shutil.copy` destination, `os.rename` both ends, `fs.writeFileSync`, `File.write`, perl `open(F, '>', p)`, …, also
  given as keyword arguments: `rename(target=…)`, `shutil.copy(dst=…)`), and the
  commands it launches (`os.system`, `subprocess`, `execSync`, `system`, backticks) are parsed as Bash. Only a target
  held in a variable falls back to the path-like literals and to the literals assigned to a variable. Reading a file of the run and writing elsewhere is no longer
  refused.
- Dispatcher guard, more commands that write: `unlink`, `install -d`, `mktemp`, `awk -i inplace`, `curl -o/-O`,
  `wget`, `tar x/c`, `unzip`, `patch` (the tree, `-o`), `git` subcommands that change the work tree (checkout, switch,
  restore, reset, clean, stash, apply, pull, merge, rebase, worktree, submodule, …; `-C DIR`), and the commands that run
  other commands (`eval`, `xargs`, `find -delete/-exec`, `timeout`, `nice`, `stdbuf`, `watch`, `flock`).
- Dispatcher guard: the hook stays linear on pathological input (10 000 unclosed `open(` in 14 ms, a 200 KB cap on
  the code and on the whole command); as a
  process it takes about 25 ms per call (29 ms before; 94 ms when it reads a 145 KB script).
- Dispatcher guard split into the package `superboris/garda/` (`garda_dispecer.py` stays the entry point named in
  `settings.json`); the compiled package is cached, so the hook starts faster than the single-file script.
- Dispatcher guard, script files: `python3 x.py`, `node`, `ruby`, `perl`, `bash x.sh`, `source`, `./x.sh` (shebang or
  extension) and `uv run [--script] x.py` are read (up to 200 KB) and their writes are targets; `make` (Makefile
  recipes, `-C`, `-f`, dependencies, up to 50 targets) and `npm`/`pnpm`/`yarn run` (package.json scripts, pre/post)
  are followed; `npm install` writes `node_modules` and the lockfile. The runner (`graf.py`, over the size cap) is
  not refused.
- Dispatcher guard, variables: `X=v`, `export`/`declare`/`local`, `for f in a b; do …`, `$X`, `${X}`, `${X:-d}`,
  `${X%suf}`, `${X#pre}`, `~`; a variable assigned once or in branches in inline code (`d='src'; open(d+'/a','w')`,
  `Path(d)/'a'`, f-strings, `os.path.join`) is resolved instead of falling back to every path-like literal. Alternatives
  are expanded to at most 16 combinations per command.
- Dispatcher guard, `xargs`: the candidates come from the producer of the pipe (`find ROOT`, `ls DIR`, `echo`, `printf`,
  `grep`); `find /tmp … | xargs rm` and `echo /tmp/a | xargs rm` pass, `find src | xargs rm` and `ls | xargs rm` are
  refused; an unknown producer still means the cwd. `-I`, `-J`, long options and `xargs env/command/sudo rm` are parsed.
- Dispatcher guard, git: `checkout -b`/`switch -c` without a start point, `reset` without `--hard`, `restore --staged`,
  `stash list|show`, `rm --cached`, `clean -n` and `branch` write nothing; `checkout -- f`, `rm f`, `mv a b` and
  `worktree add P` name their paths. `git checkout -b x origin/main` and `git switch main` are still refused.
- Dispatcher guard: `sed -I` (BSD) is in place like `-i`, and the macOS separate suffix (`sed -i .bak …`, `-i ''`) is
  neither the expression nor a file; `chmod --reference F` (with a space) reads `F`, it does not write it.
- Dispatcher guard, after the independent review of PR #100: `<<` inside `$(( … ))`/`(( … ))` is a shift, not a
  heredoc (a multi-line command with a shift used to hide every following line); prefix options are skipped
  (`sudo -n`, `sudo -u me`, `env -i`, `command -p`, `time -p`), `env -C DIR` moves the cwd and `time -o F` writes F;
  script chains run directly (`./a.sh` → `./b.sh`) get the same depth as `bash a.sh`; a script's arguments reach it
  (`$1` in a shell script, `sys.argv`/`process.argv`/`ARGV` in code that writes); `$PWD` is the cwd; a command over
  200 KB counts as a write in the cwd instead of passing unanalyzed; so does a command that cannot be read (unclosed
  quote) and a recursion deeper than the limit; `awk` programs that write (`print … > "f"`) name their files.
- Dispatcher guard, final review rounds: values that grow by doubling (`x = x + x`, `X=$X$X`) stop at 4 KB and become
  unknown (40 doublings used to exhaust memory); `2>&1 >F` targets `F` (the `1` after `>&` was dropped and `>` became
  the target); `cd` with no argument goes to `$HOME`, `cd -` goes back; more commands that write: `gzip`/`bzip2`/`xz`/
  `zstd` (in place), `zip` (the archive, the files with `-m`), `shred`, `mkfifo`, `mknod`, `pip install -t/-e`,
  `uv sync|lock|add|venv`, `cargo build|test|…`, and sed's `w FILE` command and `s///w FILE` flag.

## [0.7.1] - 2026-12-02

Serves T2 in `docs/DECIZIE.md` (time to the first builder). From the first live run of the direct route (the Delta sheet,
02.12.2026): the result passed its gate 7/7 and an independent recomputation, but the Opus xhigh plan had 3745 words and
took ~8 minutes; with the builder's ~12.5 minutes the route took ~20 minutes. A short plan brings it to ~15–18
minutes: the rest is builder time. The five-bar test plan that scored 96 had 417 words.

### Changed
- Direct route: `PLAN.md` has at most 700 words (`wc -w`) and a ~3-minute budget (an overrun goes in `REZUMAT.md`). For
  the builder it fixes only the folder, the deliverable name and a one-line gate contract (the file and keys the gate
  reads); other paths, JSON keys, notation and rendering commands are the builder's choice. A longer plan is shortened
  by whoever wrote it (the Opus dispatcher, or the planner subagent via SendMessage). On a fallback to the full route,
  node `iesiri` are written then. Source of the numbers: the local folder `Test_Plan_Superboris_FiveBar_2026-12-01` (`REZULTAT.md`,
  `_evaluare/NOTE.md`) and the Delta run's `REZUMAT.md`; different tasks, so a correlation, not a cause.
- Direct-route target: ~15–18 minutes (plan ~3, gate ~1, builder ~10–12, check ~2); it was "at most 10 minutes".
- `docs/DECIZIE.md` T2: the first live measurement of the direct route.

## [0.7.0] - 2026-12-02

Serves T2 and T4 in `docs/DECIZIE.md`. Requested by the user on 02.12.2026, after the five-bar test (one-page sheet,
blind evaluator, 100-point hidden gate): the plan added +26 points with Sonnet and +12 with Opus, the stronger model +6
on top of a good plan, the critic +1.

### Added
- Automatic route selection: `graf.py traseu --livrabile N --module M --minute K [--mod] [--analiza]` returns `direct`,
  `rapid` or `complet` with the reason (`alege_traseu`). `direct` = one deliverable, one module, at most 30 agent
  minutes: plan → one builder → executable gate, no graph, no herdr tabs, no critic (`superboris/SKILL.md`, "Traseul
  direct"). The fast mode is still chosen only on request.
- Hook: "superboris complet", `--complet`, "în mod complet" force the full route; with no mode the hook now reports
  `mod = auto` ("traseu = automat"). The fast mode is read only from "superboris rapid", `--rapid`, "în mod rapid":
  "fast mode" and a bare "mod rapid"/"mod complet" are too often task text ("adaugă un fast mode").
- The runner keeps Sonnet and Haiku away from `planner`, `analiza` and `meta`, also when the chain comes from the
  Meta-Agent (`_rutare_meta`), a node's `agenti` or the `preluare` list; a slow analyst is replaced from the `analiza`
  chain (not `rapid`), and its time limit is measured on that chain.

### Changed
- The plan is written only by Opus 5.5 at high effort, never by Sonnet (user decision, 02.12.2026): `rutare.planner`
  and `preluare.planner` are `claude-opus-xhigh → claude`.
- The analysis runs only on Opus as well: new alias `claude-opus-high` (Opus 5.5, effort high); the lenses start on
  `claude-opus-high`, `claude`, `claude-opus-xhigh`, and `preluare.analiza` is `claude → claude-opus-xhigh`.

## [0.6.8] - 2026-12-01

Serves T2 and T4 in `docs/DECIZIE.md`. The items left for the next PR by the review of PR #96 (rounds 3 and 4).

### Fixed
- `livrabil_de_produs`: an output directory `tests/` (or `calc/tests/`, `__tests__/`) is no longer a product
  deliverable, so a plan "module + tests/" keeps `livrabil_unic`. Before, only the parent directories were checked.
- The mutant-count check in `REZUMAT.md` catches "Mutanți omorâți: 6/6" (colon after the verb).
- Dispatcher guard: flags stay in a command's arguments and are parsed per command. `dd` writes only `of=…`
  (`if=` is no longer a target); the values of `truncate -s 0` and `touch -t STAMP` are not paths; `cp/mv/ln/install -t DIR` write to
  `DIR`; `>|` is a redirection; `sed -i ''` (macOS) does not take the expression for a path. The sources of `mv`
  are now writes (they leave the run folder, like `rm`); round 1 had let `mv src/a.py /tmp/b.py` through.
- Dispatcher guard, after the review of PR #99: attached and combined flags are understood (`cp -rt DIR`, `-tDIR`,
  `--target-directory=DIR`, `sed -ni`, `sed --expression=… -i`), and `|&` separates commands like `|`. The guard
  stays a heuristic: interpreters (`python3 -c`) and relative targets after `cd` are still not seen.
- `livrabil_de_produs` also checks the last path component, so an output named exactly `test` or `tests`
  (a file or a directory) is never a product deliverable.
- `livrare.py` creates the GitHub release after the tag (notes = the version's changelog section, asset = the
  `--zip` archive) and skips it when it already exists. Deliveries 0.5.11–0.6.7 had only pushed the tag, so the
  latest release stayed v0.5.10; those releases were added by hand on 01.12.2026.

## [0.6.7] - 2026-12-01

Serves T2 and T4 in `docs/DECIZIE.md`. Lessons of the A/B run on `calc_py` (01.12.2026): both sides passed the
hidden gate, but superboris took ~50 min of work and ~43% of the 5h quota against 1 min 35 s for plan mode.

### Changed
- `livrabil_unic` is computed from the plan: tests, test configuration and method documents (`graf_propus.md`,
  `ANALIZA.md`, `REZUMAT.md`, …) are not product deliverables. An explicit `false` over a single product deliverable
  is overridden (event `livrabil_unic` with `suprascris`); the full mode needs `livrabil_unic: complet` plus
  `modul_complet_cerut: "<user quote>"`. The dispatcher had opted out with „two nodes with an interface (tests ->
  module)”, which every code task has.
- Gate commands run without the runner's uv venv in `PATH`/`VIRTUAL_ENV`: `python3 -m pytest` no longer fails on
  correct work. A missing pytest or interpreter is a `mediu` event: the node stops with `cauza: mediu`, it is not a
  builder rejection and does not call Meta (it had cost two builder turns, a Meta and a second human approval).
- `graf.py rezumat` checks mutant counts in `REZUMAT.md` against the `mutanti_*` events of the journal (the run
  claimed 17/17, the journal had 6/6).
- `livrare.py` refuses to deliver, and to fast-forward the installed copy after a merge done elsewhere, while
  `~/.claude/superboris-fixat.json` is active (written by `/test-ab` at preparation, removed at evaluation, 6 h
  expiry). Three deliveries had moved the installed copy during the test (0.6.1 → 0.6.4).

### Added
- `superboris/garda_dispecer.py`, a `PreToolUse` hook (Write, Edit, NotebookEdit, Bash) that refuses the dispatcher's
  writes into a run folder (outside `_graf/`) while an agent works there. The dispatcher's fixtures written during
  the analysis had been attributed to the analyst, whose analysis was rejected twice. Registered by `install.sh`.

### Fixed (independent review of PR #96)
- Gate environment: only the runner's own venv is removed, and only when it has no pytest; a project venv in
  `VIRTUAL_ENV`, or a runner started from the project venv, keeps its pytest.
- `mediu` is not declared when pytest printed its summary line: the message then comes from a test, not the tool.
- Dispatcher guard: write targets are taken in command position only; for `cp`/`mv`/`ln`/`install`/`rsync` the target
  is the last argument, `sed -i` skips its expression and `chmod` its mode. It stays a heuristic: writes from an
  interpreter (`python3 -c …`) and relative targets after a `cd` pass it. Descriptor redirections (`2>&1`, `>&2`)
  are not targets.
- Mutant counts: „2 din 17 mutanți au supraviețuit” is no longer read as 2/17 killed.
- `livrare.py` tests no longer read the real `~/.claude/superboris-fixat.json` (they failed while a `/test-ab` ran).

### Known limits
- A plan without the `livrabil_unic` key only gets a warning from `valideaza`; making it mandatory would change
  ~50 existing tests and older graphs. Plans expanded by a `planner` node are not recomputed.
- The mutant-count check reads every `n/m mutanți` in `REZUMAT.md`: a historical figure or a date after the word
  is still taken as a claim.

## [0.6.6] - 2026-12-01

Repository cleanup: the two stale open PRs are finished here instead of left open (#76, #80).

### Fixed
- `aprobare: true` stops before the first node even without plan review (`revizie_plan: false`, and so every
  `livrabil_unic` run): `de_aprobat` was set only by the plan review, so those runs started without the approval
  stop and without a message (run `test_minim_superboris`, 30.11). A graph with a planner still stops once, after the
  planner fragment. From PR #76 (0.4.3), rebased on 0.6.5 with its test `test_aprobare_fara_revizie.py`. This also
  applies to `cos solve` on a composed skill (its graph has no `aprobare` key, so the default `true` holds): it now
  stops for approval before the first node, like the planner path of `cos solve` already did.

### Added
- The first real bench row, `calc_py` on 0.5.0 (accepted in 4.25 min, one iteration, no handoffs), from PR #80, appended
  to `graf/bench/istoric.jsonl` as recorded by `bench run`.

## [0.6.5] - 2026-12-01

Serves T1 and T4 in `docs/DECIZIE.md`.

### Added
- Library skill `delta-celula` v1, promoted by Sergiu-Dan Stan: the first one extracted by `graf.py competenta` from a run
  that closed on its own (A/B campaign, pair `delta_py` r1, `superboris rapid` on 0.6.4: both nodes approved at the
  first iteration, hidden bench gate R1–R5 passed, first builder at ~7.5 minutes). Its `exemplu/` carries the `picks.csv`
  input (the 0.6.3 fix) and the gates the node checks call.

## [0.6.4] - 2026-12-01

Serves T2 and T4 in `docs/DECIZIE.md`. Both A/B runs on `delta_py` (01.12.2026) show the value comes from the
analysis and the gates (superboris caught the R6 trap 2 of 2, plan mode 0 of 2) while the wide graph costs time
(2–5× plan mode).

### Added
- Rapid mode: `superboris rapid`, `--rapid`, „mod rapid” or „fast mode” (only these explicit forms; „fă rapid un
  script” is not an option). The dispatcher writes the analysis itself (no analysts, ≤5 min), the plan has at most
  3 nodes, no plan review, no system critic, formal and mutation testing only on the core module, one critic on the
  last node. Procedure in `superboris/SKILL.md`, „Modul rapid”.
- Bench strategy `rapid` (`revizie_plan`, `critic_final`, `formal`, `mutanti` off, `meta: la_probleme`), so
  `graf.py bench experiment --a lant --b rapid` measures it. It is an approximation: the bench turns formal and
  mutation testing off on every node, while the real mode keeps them on the core module; the A/B campaign
  (`/test-ab --mod rapid`) measures the real mode. It becomes the default only if the measurements say so.

## [0.6.3] - 2026-12-01

Serves T2 in `docs/DECIZIE.md` (first builder within ~8 minutes). Measured in the two A/B runs on `delta_py` of
01.12.2026: the dispatcher phase took 19 and 13.4 minutes, the Meta-Agent on the initial plan 10 and 8.5 minutes.

### Changed
- With `aprobare` (the default), the plan critic's observations no longer start a Meta-Agent: they go to
  `_graf/observatii_plan.md` and to the top of `graf_propus.md` (`observatii_pentru_dispecer` in the log), and the
  dispatcher, already an Opus session, applies the correct ones in `graf.yaml` before asking for approval. Without
  approval the Meta-Agent still applies them.
- `graf/SKILL.md`: the dispatcher does not write into the run folder while the analysis runs (its writes were
  attributed to the analysts and failed the form check twice); the result root holds only the deliverables and
  `REZUMAT.md` (the evidence stays in `_graf/`); an input file the dispatcher creates goes into `intrari`.

### Fixed
- A competence candidate's `exemplu/` now includes the run's external inputs (read by nodes, written by none), so
  `valideaza_competenta` no longer fails on a missing `picks.csv`.

## [0.6.2] - 2026-12-01

Serves T2 and T1 in `docs/DECIZIE.md` (the A/B on `delta_py`: this bug cost three rejected iterations before the
first builder).

### Fixed
- A critic slot with no agent no longer rejects the verdicts of the critics that did judge. With `critic: 2` and a
  critic chain of two agents, one of them the builder, every iteration was rejected and the node exhausted its chain
  without a single real defect (`lant_epuizat`, seen in the A/B test of 01.12.2026, node `porti`). Now, when the critic chain
  without the builder is structurally shorter than `critic`, the given verdicts count; the shortfall is logged as `critici_insuficienti` and shown in the audit warnings, as `CLAUDE.md`
  requires for a weakened guarantee. A transient shortfall (quota, exclusion) and no critic at all still reject the node. `critic_efectiv` numbers the
  slots that judged (`loc`, `total`), so the audit stays complete.

## [0.6.1] - 2026-12-01

Documentation and layout only; runs behave as in 0.6.0.

### Added
- `docs/DECIZIE.md`: the repo's own decision sheet in the four steps (end state: beat Claude Code plan mode on the
  bench's hidden gate at no more than 1.5× its median time by 01.03.2027; conditions T1–T5; investment; impact vs
  effort with the DA and NU lists). The adaptive skill router (`cos.py`) stays an active direction by the user's
  decision. `CLAUDE.md` states the end state and asks every PR to name the DA item it serves.
- `docs/REFERINTA.md`: the reference half of the README (`/clear` between tasks, competences step by step, node
  fields and `rulare:` options, agents and routing, verification and audit, measurement, what stays on disk,
  commands, Windows, development), with links rewritten for its folder.

### Changed
- README: 57 KB → 26 KB; it keeps the summary, principles, the run diagram, governance, a short competences section,
  installation, usage, policy and caveats, and links to the reference.
- `CHANGELOG-archive.md` moved to `docs/arhiva/`; links in README, CONTRIBUTING and the archive itself updated.
- `/livrare` step 1 no longer asks for a `docs/ANALIZA.md` entry (it contradicted `CLAUDE.md`): the CHANGELOG entry
  and the DA item named in the PR replace it.

### Removed
- The five “Mutat” pointer stubs in `docs/` (`Cognitive_Operating_System.md`, `COS_Importanta_memoriei.md`,
  `COS_Limbaje_si_Reprezentare_Cognitiva.md`, `orchestrare_2027_2029.md`, `PLAN_articole_2026-11-28.md`); the links
  that used them (`docs/REFERINTE.md`, `docs/SPEC_skill.md`, `docs/arhiva/ANALIZA.md`) point into `docs/planuri/`.

## [0.6.0] - 2026-12-01

The four steps of fast decision making (begin with the end, what must be true, the investment, impact vs effort with
a NO list), plus “action creates information” and “what must be true so it does not happen again”, merged into the
method. Each step sits on the mechanism that already did part of its job; only the missing part is new.

### Added
- `rulare.succes` (step 1): one measurable sentence, written by the dispatcher and shown to the user before work
  starts. It reaches the analyst, the plan critic, the Meta-Agent and the system critic, is part of the approval
  fingerprint and of the system critic's verdict fingerprint; `graf.py valideaza` warns when it is missing. A blank
  value is refused.
- The decision analyst (`analiza: decizie`, the new default; `templates/analist_decizie.md`): one node, `an_decizie`,
  on the strongest agents of the `analiza` chain with one critic, instead of three lenses plus a synthesis.
  `analiza: lentile` keeps the three-lens team.
- `ANALIZA.md` follows the four steps in both modes: `## Starea finală` (with the real problem), `## Ce trebuie să
  fie adevărat` (the R blocks, unchanged), `## Investiția`, `## Impact / efort` (2×2, `### DA`, `### NU`).
  `verifica_analiza` rejects a sheet without a DA or a NU list holding at least one item. An analysis in the
  pre-0.6.0 shape stays valid for a resumed run (`probleme_analiza_finala`), and the briefs of such a run keep the old
  wording, without DA/NU sentences that would point at sections it does not have.
- Failure conditions (step “so it does not happen again”): a failed or blocked node's negative-memory entry gets
  `conditii`, the first objections of the last critic that rejected it, or its gate command when no critic did.
  They reach the next similar run's analyst and appear in `retro.md` under “Ce trebuie să fie adevărat ca să nu se
  repete”.

### Changed
- Plan review: `revizie_plan: true` now means one plan critic that judges from both perspectives (correctness and
  system); two critics only with `revizie_plan: complet` or above 6 nodes (`PRAG_PLAN_MARE`). Values other than
  `true`, `false` and `complet` are refused: a `graf.yaml` with a string such as `"da"` or `"true"`, which used to run
  as truthy, now stops at load with a `ValueError` naming the key.
- Briefs: the planner builds nodes only from the DA list; the plan critic, the Meta-Agent and the auditor treat work
  from the NU list as out of scope; the system critic and `REZUMAT.md` say first whether the end state was reached.
- The analysis graph sets `livrabil_unic: false` explicitly, so `valideaza` no longer proposes it there.
- README principles, the “Cum decurge o rulare” diagram and the steps in `graf/SKILL.md` and `superboris/SKILL.md`
  are rewritten around the four steps.

## [0.5.11] - 2026-12-01

### Added
- `REZUMAT.md`, the compressed end-of-run summary the dispatcher writes and the only thing it reports in chat: a
  `Verdict:` in 1–2 sentences, the main risk's cause with a confidence percentage, exactly 4 numbered options and the
  evidence as bare paths, at most 120 words. `graf.py rezumat <graf.yaml>` checks the form (exit 0 / 1) and regenerates
  the audit; a malformed summary becomes an audit warning (`REZUMAT.md: …`). Reading speed is the bottleneck: the rest
  of the run is evidence.
- `retro.md`: “Bucle pe nod” (builder turns, failed checks, critic rejections, escalations, repeated errors, ignored
  feedback per node), the realized parallelism against the planned width (“realizat X din Y planificate în paralel”)
  and “Memorie”: every memory file written since the run started, its format and where it stands in git (tracked,
  modified and uncommitted, intentionally ignored, new, outside the repo). `graf.stare_git` gives that status.
- Bench task `delta_py`: a delta-robot pick-and-place module (kinematics, S-curve, cycle time, CLI with an SVG map),
  stdlib only, with an incomplete specification and two unannounced traps (a per-pick requirement that is impossible at
  the workspace edge, an ambiguous “maximum speed”). The hidden gate is proven on a reference solution and four plausible
  wrong variants.

## [0.5.10] - 2026-12-01

### Changed
- README: the `hook_repetare.py` paragraph matches the delivered hook (matcher `Bash|Agent|Task`, only unselected pytest
  runs, reviews keyed by description, untracked file content in the fingerprint). Documentation only; the version
  grows because `livrare.py` requires it.

## [0.5.9] - 2026-12-01

### Added
- `invatare/hook_repetare.py`, lesson L60 at level 3 (the user's approval, 01.12.2026): a `PreToolUse` hook on Bash and
  Agent denies a second full test-suite run, or a second review round, on exactly the same code (same HEAD, same
  uncommitted diff and untracked files with their content) in the same session, since it can no longer change the
  decision. Only a command that actually runs pytest with no selection counts: `-k`, `-m`, `--lf`, `--collect-only` or
  any positional path is a targeted run; `pip install pytest` or a commit message mentioning it is not a run. A review
  is an Agent/Task call whose description says so; parallel reviewers with different descriptions both pass.
  `SUPERBORIS_REPETA=1` lets an intentional repeat through. State is locked per session and pruned after 7 days.
  Installed by `install.sh` (matcher `Bash|Agent|Task`); any error exits 0 without output.

## [0.5.8] - 2026-12-01

### Fixed
- Audit: a `critic_aceeasi_familie` event showed in `audit.md` with agent “-” and never reached the warnings. It now
  names the critic and the builder in the chronology and adds a line under `## Avertismente`, so whoever signs sees
  that the critic shares the builder's family. The `critic_efectiv` line is labelled “verdict efectiv” instead of
  reading as a second, file-less approval by the same critic. Found by the auditor on a live `calc_py` bench run.
- `livrare.py`: `bench run` from the installed copy appends to the tracked `graf/bench/istoric.jsonl`, and the next
  delivery refused the copy as having uncommitted changes. Before merge, appended rows are tolerated when the delivered
  branch already contains them (removed or changed rows, or rows the branch lacks, still block). After merge, the
  fast-forward keeps the local rows, resets the file, pulls, and appends back any row `main` lacks: none is lost.
  The same-family warning is one line per critic/builder pair, with its nodes.

## [0.5.7] - 2026-12-01

### Fixed
- The window left open in 0.5.6 is closed: a write to `stare.json` between the runner's check and its own replace was
  overwritten unseen. The old state is now moved aside atomically (`stare.json.prev`) and its hash checked, the new
  one is put in place with `os.link`, which fails if a foreign `stare.json` appeared in between, and `.prev` is checked
  again at the next save (writes through a file opened before). For a few microseconds between the move and the link
  `stare.json` is absent; readers in other processes treat it as not yet written. Two runners saving the same run
  still raise nothing.

## [0.5.6] - 2026-12-01

### Fixed
- A write by an agent into the runner's own `_graf/stare.json` or into `graf.yaml` (approvals, the authorised plan)
  went unseen: `scrieri_in_afara` skips `_graf/`. The runner now keeps the hash of the state it last wrote and the plan
  bytes from the start; a change from outside logs `stare_runner_modificata`, restores both, and nodes not yet started
  stay `blocat` (cause `stare_runner_modificata`) for a human to decide. The run also ends with exit 2 when it happens
  on the last node, the record stays in `stare.json`, and the plan is restored atomically.
  A manual edit of `graf.yaml` while the run is going is reverted the same way: change the plan after the run stops.
- `bench compara --experiment` compares only the newest code version in which both strategies ran; before, rows of
  older code were pooled into the same A/B.
- `metrici`: a repeated `aprobat` without a new turn (a resumed node) no longer counts twice, so `acceptate` cannot
  exceed `incercari`.
- Adaptive routing builds the profile once under the run lock (it read every journal once per thread), and an
  unreadable `SUPERBORIS_PROFIL` (left over by a stopped experiment) logs `profil_inghetat_invalid` and falls back to
  the live profile instead of a `KeyError` in the node thread.
- Test: a Meta batch adding `n` and `N` is refused at apply time (same folder on macOS).

## [0.5.5] - 2026-12-01

### Changed
- Claude only, by the user's decision of 01.12.2026: `graf/agenti.yaml` defines just `claude-haiku`, `claude-sonnet`,
  `claude` and `claude-opus-xhigh` (plus the two shell agents used by tests). agy, qwen, grok, vibe, gemini,
  opencode and hermes are removed, and every `rutare` chain is Claude-only. The `analiza` chain is
  `claude-sonnet, claude, claude-opus-xhigh`, so the three lenses still start on three different agents. With the
  Claude quota exhausted a node now stops with `cauza: cota` instead of falling back to another family. The
  `sandbox` section keeps only `claude`. The runner refuses any other agent kind even if it is added to `agenti.yaml`: `KINDS_PERMISE`
  (`claude`, plus `shell` for tests) gates both routing (`disponibil`) and launch (`porneste`).

### Fixed
- The analysis synthesis node got an empty agent list on a Claude-only chain: it picked only non-Claude agents.
  It now falls back to the strongest Claude agents (`claude-opus-xhigh`, `claude`).

## [0.5.4] - 2026-12-01

### Added
- Single-coordinator guard on node outputs: when an output changes between the gate and the approval (another
  process, a critic that rebuilds), the gate is re-run on the current files. If it passes, the approval goes on
  (`iesiri_schimbate_dupa_poarta`, and the audit sees a gate with the approved hashes); if it fails, the node
  fails with cause `scriitor_strain` (`tip: iesiri`) and the run stops starting new nodes.

## [0.5.3] - 2026-12-01

Full-code review (8 parallel reviewers, each finding reproduced); 12 bugs fixed, each with a test that failed first.

### Fixed
- Analysis reports: a `# comment` inside a code block closed the R/Q block and dropped the following fields.
- Bench: time is compared only over accepted runs (a quota-cut run gave a false time regression); a truncated
  `istoric.jsonl` line no longer stops `bench compara`.
- Meta-Agent can no longer delete a node in `coordonare` from another thread; `trece` on a deleted node returns
  False instead of `KeyError`.
- `depinde_de` / `agenti` written as a string or `null` are normalised to lists in `verifica_graf`.
- Absolute or `~` paths in `protejat` no longer crash `Path.glob`.
- `graf.py auto` without a task (or with an empty one) exits with usage instead of `IndexError` or a real run.
- `mutanti.fisiere` written as a string no longer yields zero mutants.
- Audit: an output folder written without `/`, `.`, or a case-different name no longer reports a false
  missing output; a malformed `contributii.json` no longer stops `responsabilitate`.
- Quota: "resets in 30 mins" / "2 hrs" are parsed instead of falling back to 5 hours.

## [0.5.2] - 2026-12-01

Adaptive orchestration, after an external critique: the system was well governed but had no measured loop that makes it
better over time. Plan and acceptance criteria: `docs/planuri/ORCHESTRARE_ADAPTIVA.md`.

### Added
- `graf.py metrici`: per agent × role and agent × competence, from the run journals: attempts, accepted results, rate,
  median turn time, agent-minutes per accepted result, failed gates, repeated errors, hand-offs, critic verdicts, and the
  approval stops per run. Each attempt is weighted down with age (half-life 30 days).
- `rulare.rutare_adaptiva` (opt-in): builder chains (`mecanic`, `cod`, `continut`) are ordered by the time-weighted
  accepted rate, with the chain position as prior and a small exploration bonus; under 3 weighted attempts the chain
  decides. Judgment roles keep their chain (there, "approved" measures leniency). The turn records the model, and turns of
  another model do not count, so a changed model starts a fresh profile. The decision is logged (`rutare_adaptiva`).
- Node field `competente`, recorded in the turn; `din_competente` sets it; the profile of the node's competence
  (from 3 attempts) wins over the role profile.
- `bench experiment --a lant --b adaptiv` and `bench compara --experiment A B`: A/B strategies on the same tasks, order
  alternating each repeat; promotion (exit 0) only with no regression on any task and a gain above noise, as a
  recommendation (the default changes through a PR). The profile is frozen when the experiment starts
  (`SUPERBORIS_PROFIL`), so `adaptiv` does not learn from the experiment's own runs.

### Changed
- Meta-Agent: a new node no longer needs approval when it carries no risk: only the keys `id`, `tip`, `brief`,
  `agenti`, `iesiri`, `critic`, `max_iter`, `intrari`, `resurse`, `depinde_de`, `competente` (a `verificare` command
  or any other key means risk), outputs only under its own `_graf/noduri/<id>/` (or, for `imparte`, the split node's
  outputs), agents already authorized, not a planner, no `critic` at or below 0, an id not in the plan. The runner's own
  files under `_graf/` stay out of reach. New deliverables, budget, security, weaker checks and deletions still need
  approval. The Lean model (`GardaMeta.lean`) carries the weaker invariant, with its proofs redone (461 theorems,
  standard axioms only); the first version accepted any `verificare` and all of `_graf/`, caught by the independent review. A second review closed three more bypasses: paths
  are compared after `norm()` and any `\`, `:`, leading `~` or absolute path is a risk (a backslash path reached
  `_graf/stare.json` on Windows); a free node is only `mecanic` or `continut` and never one that turns formal checks on
  (those run agent-written code in the runner); ids starting with `_` or equal under casefold to an existing node are a
  risk. Turning `formal` on for any node now needs approval too (`formal activat`), a gap older than this release.
  A third review closed the rest: a free node must declare at least one output (with none, `scrieri_in_afara` had
  nothing to check), `agenti`, `iesiri` and `competente` must be lists of strings, `critic` is 1..3 and `max_iter`
  1..8 (no cap meant a free node could burn quota). Any Meta action with a non-list list field (`agenti: "slab"`) is
  refused instead of crashing the node thread in `lant`. With `rutare_adaptiva`, the in-run penalty still sinks an
  agent rejected now, over the profile from the journals.
- `bench compara` and the full baseline of `bench compara --ablatie` leave out `bench experiment` rows (`strategie`),
  half of which ran with another routing; before, they could flip the version-to-version gate.
- A Meta action whose `agenti` or `competente` is not a list of non-empty strings (competence names: letters, digits,
  `_.-`) is refused, and `metrici` skips
  such competence names in old journals: one `competente: [{...}]` line used to stop `graf.py metrici` and every
  adaptive run. The profile frozen by `bench experiment` now drops turns of another model, like live routing.
- The competence profile (`agent|@name`) counts only builder turns: critic turns on a competence node were attempts
  that could never be accepted, which demoted any agent that also judged those nodes.

### Fixed
- Stale Codex mentions in `graf/SKILL.md` and `README.md` (review of 0.3.2).

## [0.5.1] - 2026-12-01

### Fixed
- Claude Code's "You've hit your 5-hour limit · resets 2:50pm" is recognised as a quota message. Before, the agent
  was classed as silent, the quota was never recorded, and the node failed with `niciun_agent_disponibil`
  (bench run of 01.12.2026, `tva_py` and `plan_py`).

## [0.5.0] - 2026-12-01

- Add an opt-in adaptive competency router with a local experience queue, bounded deterministic or DSPy-labeled compilation, held-out evaluation, human approval, shadow canary and monitored rollback. `graf.py cos solve` hands the selected graph to the existing runner with a call budget. See [the experiment protocol](docs/COS_adaptive_learning.md).

- Accelerate plan validation and output discovery for literal paths and globs. Skip prompt cleanup on edits that cannot activate the skill.
- Quote brief and completion paths with spaces to prevent completed turns being classified as silent.
- Record failed composed nodes against their source competency for review. Promotion validates a private snapshot with executable positive and negative checks. Explicitly empty memory roots now disable the scan.

## [0.4.2] - 2026-12-01

### Removed
- Codex is out of `agenti.yaml`: the four entries (`codex-luna`, `codex-terra`, `codex`, `codex-astra`), their `chatgpt` quota and every place in the chains. The user no longer has Codex, and the account had already started refusing `gpt-6.2-sol` and `gpt-6.2-astra`. With no Codex agent left, model discovery from `~/.codex/models_cache.json` adds nothing either, since it needs a base agent of that kind. The risk lens of the analysis starts on `agy-hydrogen`. Runner support for the `codex` kind stays (sandbox policy, `/new`, folder trust), so an entry added back works again.
- The lost prompt seen right after `/new` (twice, on Codex) goes away with Codex. Claude's `/clear` delivered the next brief in both live probes of 30.11.
## [0.4.1] - 2026-12-01

Cost proportional to the task, after a single 20-page document run rated 2/5: it consumed a full 5-hour session
plus other models' quota (analysts, two plan critics and the Meta-Agent, a gate with one fixture per criterion,
three full visual passes over 24 pages, and a second coordinator writing into the journal).

### Added
- `rulare.livrabil_unic: true`: no plan review, Meta-Agent only on problems, no system critic, and a default
  budget of 60 agent-minutes when `max_minute_agent` is absent; the `livrabil_unic` event lists what changed.
  `graf.py valideaza` suggests it for graphs of at most 2 nodes that don't set it.
- Single-coordinator guard: a line written into `log/evenimente.jsonl` by another process during the run logs
  `scriitor_strain`, blocks the nodes not yet started (cause `scriitor_strain`) and stops the run cleanly.
- `graf/scripts/foi_contact.py`: contact sheets (8 pages per PNG) for one visual pass.

### Changed
- Critics look at documents once, on contact sheets; the system critic no longer repeats the page-by-page pass.
- Planner rule „Sarcină mică”: a single deliverable (any document length) skips the analysis and gets a gate of
  at most 7 checks with one correct and one wrong fixture.
## [0.4.0] - 2026-12-01

- Agent completion markers are checked immediately and then every second. Terminal status checks for distinct reserved team tabs can run concurrently.
- Dependency dispatch wakes on worker completion. The previous two-second polling interval remains the upper bound for periodic housekeeping.
- Plans now identify decisive assumptions, interface examples and end-to-end acceptance evidence. Initial reviewers trace a requirement through integration and challenge the proposed approach.
- Runs with no explicit Meta policy use `la_probleme`. Approved dependencies can release downstream work immediately. Select `meta: mereu` to review successful intermediate nodes. This also applies when resuming an existing YAML plan that omits the setting.

## [0.3.1] - 2026-11-30

The 21 findings left from the independent Codex review of 0.3.0. Each fix came with a test that failed first; the work was split over four Codex agents and merged by hand.

### Fixed
- #1 A stale thread can no longer approve a node that Meta restarted: every execution is numbered and only the current one may approve.
- #2 Re-running a producer sends its approved consumers back to waiting, transitively; if a consumer is still working, the Meta action is refused with a reason (partial: no automatic retry).
- #3 An approval covers the node definition it verified; after an edit of the gate in YAML, `resume` re-verifies the node, and the audit refuses an approval of another definition.
- #4 `resume` treats a stop as approval only once the proposal was fully published.
- #6 A parallel Meta intervention no longer overwrites a proposal that is already waiting.
- #7 A node deleted by Meta stays deleted on `resume` while its YAML definition is unchanged.
- #8 A fourth `INTREABA` is not a delivery: the gate needs `GATA`; dialog exhaustion is logged on its own.
- #12 Claude aliases share the account quota (`cota: claude`); a per-model limit still marks only that alias.
- #14 `critic_alt_model: false` excludes the builder family on every hand-over, takeover and the `rapid` chain.
- #15 `run` and `resume` refuse output collisions in the effective plan before dispatching.
- #16 The ordering check accounts for early blocking and quorum.
- #17 Strict outputs judge a write into a neighbour's output by the neighbour's execution window.
- #18 With `sandbox: strict`, verification commands written by agents (planner, Meta, mutants) and formal properties do not run; the refusal is logged and listed in the retro (partial: commands written by a person still run with the runner's rights).
- #19 In `memorie: proiect`, briefs only read the negative memory of the current project.
- #20 The audit checks the declared outputs of every node, `_`-prefixed ones included.
- #21 The audit accepts an approval obtained through the second opinion and ties verdicts to the approved attempt.
- #22 Meta needs approval to disable or weaken formal checks or mutants that were approved.
- #23 Skill extraction requires a favourable saved run result and, when enabled, a valid system verdict.
- #24 The guard and the execution compute the number of critics the same way (planner at least two).
- #25 The retro pairs overlapping Meta interventions by id.
- #26 `auto --sandbox` is kept as an alias of the default; `--sandbox=strict` selects strict mode.

## [0.3.0] - 2026-11-30

### Changed
- Breaking defaults. A run with the key omitted now stops for approval (`aprobare: true`; the stop is the plan review or a planner fragment, not every hand-written graph), rejects a write outside `iesiri` when attribution is sure (`iesiri_stricte: true`), and starts the sandbox (`sandbox: true`). `izolare` stays `niciuna`. `false` on either guard is still allowed and is logged (`iesiri_stricte_oprit`, `sandbox_oprit`).
- `superboris auto` and `--auto` no longer skip approval. The opt-out is „fără aprobare”, `--fara-aprobare`, „no approval” or „without approval”. `graf.py auto` always writes `iesiri_stricte: true` and `sandbox: true` (or `strict` with `--sandbox=strict`), including with `--fara-aprobare`.
- Sandbox entries: grok adds `--sandbox workspace` and keeps `--always-approve`; qwen adds `--sandbox true` and keeps `--yolo`; Claude drops `--dangerously-skip-permissions` and adds `--permission-mode auto`. Claude is `nivel: permisiuni`. grok and qwen are `nivel: partial` (grok still reads the host; qwen's macOS profile is permissive-open). Neither is a kernel jail: the journal writes `sandbox_partial` and the retro names them. Codex and agy stay `nivel: os`. `sandbox: strict` may still start Claude and says so. vibe, opencode, hermes, gemini and shell stay uncovered. Auto mode replaces `acceptEdits`, which stalled a live critic for 2 min 47 s at a bash permission dialog until the runner handed the node to Codex and both wrote a verdict.
- Episodic memory defaults to the run folder (`memorie: proiect`; a boolean `true` now means the same, not a sweep of `~/Downloads`). The search includes `<folder>/_graf/stare.json`, not only runs nested a level below. `memorie: global` is the old sweep and is logged (`memorie_globala`). `SUPERBORIS_RULARI` still wins. `graf.py memorie`, `graf.py lacune` and `graf.py lacune "<sarcină>"` read the current directory.
- Docs diet. `docs/ANALIZA.md` is a stub; the long journal is `docs/arhiva/ANALIZA.md`. COS, the article plan and `orchestrare_2027_2029/` are under `docs/planuri/` and are labelled as plans, not measurements. Changelog sections through 0.2.58 moved to `CHANGELOG-archive.md`. The version moves when run behavior changes, in a batch, not on every commit.
- `graf/bench/istoric.jsonl` is no longer gitignored, so a real bench row can be committed. This release does not add a row. `bench compara` still exits 2 until one exists. `biblioteca/STARE.md` repeats the fivebar provenance: the run stopped on quota, the skill was not extracted by `graf.py competenta`, and it is unsigned.

### Fixed (found on live runs, 30.11)
- The takeover event is `preluare`, with the list the agent came from (`lista`). It was `preluare_claude` even when the `preluare` list held another Grok. The audit and `agrega.py` still read old journals.
- `/clear` and `/new` go out without `--wait`. They do not start a turn, so herdr answered `agent_prompt_stalled` after 5.4 s on every task (measured on Claude Haiku); without `--wait` the command takes 0.3 s and the conversation empties the same way.
- Clean between tasks (independent Codex review, 30.11): `/clear` is not sent while the agent is still working or blocked; the tab dies instead (`context_negolit`). An agent handed off as silent, blocked or timed out loses its tab, so it cannot write late into the work given to another agent. A live run in the same folder keeps its team tab. A fresh `run` moves the previous planner fragments to `_graf/graf_nou/vechi/` instead of reusing them.
- A sandboxed run closes its team tabs when it ends (`echipa_inchisa`). A sandboxed tab is tied to its folder, so no later run elsewhere could take it, and every run left orphans in herdr. Without sandbox they stay for the next run; a stop for approval keeps them for `resume`.
- An old graph without `sandbox` whose `_graf` lies outside `dir` now fails with a message that names the new default and the fix (`sandbox: false` or move `_graf`). An empty `memorie:` means `proiect` instead of raising.
- `graf/SKILL.md` step 1b (lesson L60, level 2, approved by the user): while the analysis or the runner works, Claude starts every independent check in the same message, including the independent review on another family with quota, read-only.
- `codex` (Sol) is a fallback in the `judecata` and `planner` chains, so the auditor and planner still find an agent when only Claude and Codex have quota.

### Not in this release
- No second live run that finishes by itself with a full audit, no signed skill from `graf.py competenta`, and no bench measurement against a single agent. Those still require a real herdr run and quota.

## [0.2.62] - 2026-11-30

### Changed
- Between tasks the runner clears the agent conversation (`/clear`; Codex uses `/new`). A new iteration of the same node is a new task. A mid-task question (`INTREABA`) does not clear, and the model and effort stay fixed on that tab so the prompt-cache prefix stays warm. An agent with no reset command is killed and the next task is born in a new tab. Episodic memory, the skill library, `stare_agenti.json` and lesson notes are not cleared.
- grok, agy, opencode and gemini have `reset: /clear`. hermes still has none, so its tab is replaced between tasks.

## [0.2.61] - 2026-11-30

### Changed
- Routing chains keep Claude, Codex, Grok, agy (Gemini) and Qwen. Vibe stays defined for an explicit `agenti:` list and is in no chain. Grok is the last reserve and is not in `rapid`.
- The first check before analysis or any tab is the quota of those five families, in that order (`epuizat_pana` in `graf/stare_agenti.json`). The order is the inventory, not the strength order of each chain. A family without quota is taken by Claude (`preluare`), not by the next external agent. Agents that share a `cota` key are skipped together.

### Fixed
- The `graf` skill description is a quoted YAML string. An unquoted colon in the quota sentence stopped the skill from loading.

## [0.2.60] - 2026-11-30

### Added
- `docs/COS_Limbaje_si_Reprezentare_Cognitiva.md`: languages, formats and cognitive representation (ACR, CSL, levels L0–L4). Each claim that the code already exists is checked against the tree (`tests/test_doc_cos.py`, section „Ce există deja”).
- L1 capability index: `capabilitati()` writes `biblioteca/capabilitati.json` from the registry, and `lizibilitate()` reports Tokens to Understand (`graf.py capabilitati`).
- First validated library skill, `fivebar-cinematica` v1: planar five-bar forward and inverse kinematics, workspace and series/parallel singularities. Promoted by Dan Stan. The graph run stopped on quota before `graf.py competenta` could sign it; promotion ran the checks with `--ruleaza-comenzi`.

### Changed
- Revalidation of a promoted skill follows the registry hash. `valideaza` runs that skill's commands without `.semnatura` only when the folder is the library copy, `stare` is `validat`, and the folder hash still equals the last registry entry. A file changed after promotion blocks the commands again. An unsigned candidate outside the library still needs `--ruleaza-comenzi`. Bytecode (`__pycache__`, `*.pyc`) is not copied into that check: it is outside the hash, and Python would otherwise import it instead of the source.
- A critic does not treat an author-written `--autotest` as proof of a deterministic gate. It probes a few plausible bad inputs with the gate's own `verificare` command (`graf/templates/reguli_critic.md`).

### Fixed
- `graf.py capabilitati` reads the registry and rewrites both registry files under the same lock, so a concurrent skill-stat update is not replaced by a stale snapshot.
- `directa` and `singularitati` raise `ValueError` on a non-finite joint angle. NaN used to come back as a point, or as an empty singularity set.
- `biblioteca/.biblioteca.lock` is gitignored. It is the registry lock, written on promotion and on stat updates.

## [0.2.59] - 2026-11-29

### Fixed
- Mutation gate: a verification timeout is not a killed mutant. A layer that measured nothing (the clean copy
  timed out, every mutant timed out, or every copy failed) does not pass. A clean copy whose check really fails
  still skips the mutants. No code to mutate stays a logged pass.
- Release refuses a pull request whose base is not `main`, before the merge and before tagging an already-merged
  pull request.
- `invatare.adauga` rolls the lesson file back when the registry append fails, so a lesson is not left active on
  disk with zero registry events. A retry after that failure writes the lesson once.
- `install.sh` rejects a hook entry that is not an object (and a `hooks` value that is not a list) before it
  creates any skill symlink.
- The rainbow matcher (`hooks/register.ts` and the compiled `hooks/register.js`) ignores the same system blocks as
  `superboris_hook.citeste` (pasted content, task notifications, agent and cross-session messages). Blanks keep
  their length, so match positions stay valid in the original text. The compiled loop reads `matchAll` as an
  iterator, so it no longer drops every match. CI installs Node on the test job, so the parity test is not skipped.

