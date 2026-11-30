# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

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

## [0.2.58] - 2026-11-29

### Added
- `docs/Cognitive_Operating_System.md`: the vision the repo will develop towards — a self-extending, skill-centric
  cognitive infrastructure that keeps evolving even with an unchanged model (model-agnostic, skill-centric,
  self-extending, evidence-driven, governed autonomy). The next research problems, named by the user: skill
  formalization, the learning mechanism, and the acceptance criteria for a new skill. A reference architecture,
  not a claim of scientific novelty; no code change.
- Skill formalization (first COS research problem): a skill now declares a file `contract` (`intrari`/`iesiri`) in its
  `SKILL.md` frontmatter, derived deterministically from its graph (`competente.contract_graf`: outputs are the union of
  node `iesiri`, inputs are what no node produces internally). Validation rejects a missing or drifted contract (gate
  A7) and promotion records it in the registry. Executable spec in `docs/SPEC_skill.md`: the skill tuple, model
  independence, acceptance gates A1–A13 with their tests, an honest SRL mapping, composition, and the gap to the COS
  skill-package. Five new tests fail without the gate; no Lean-model guard changed.
- Content contract and contract-driven composition (skill formalization, continued): a skill optionally declares
  `scheme` (per boundary file `{tip, chei}`, tip in text/json/yaml/binar), inferred from the example at extraction and
  checked at validation (gate A14). `compune` now derives cross-skill dependencies from contracts (a consumer node
  reading a file another skill produces gets an edge to the producer, matched with `norm`/`suprapuse`) and refuses
  incompatible interfaces (same tip, required keys ⊆ guaranteed keys). Eight new tests fail without it.
- `docs/COS_Importanta_memoriei.md`: the memory rationale for the COS direction — memory as the central infrastructure
  that turns problem-solving into cumulative competence (episodic/procedural/negative memory, metamemory, the
  consolidation loop, governed forgetting/correction). Reference for the second research problem (the learning
  mechanism); no code change.
- Learning mechanism, first bounded increment (second COS research problem): `competente.invata` learns
  deterministically from a finished run — structured reflection, governed negative memory (`negative.jsonl`, surfaced
  to analysts alongside episodic memory), and a consolidation/reuse decision (a novel successful run proposes a skill
  candidate; one already covered by a skill reinforces reuse). New CLI `graf.py invata <graf.yaml>`. Promotion stays
  human; the candidate passes the same acceptance gates. Spec in `docs/SPEC_invatare.md`; eight new tests fail without it.
- Learning mechanism, second increment (spec §6): the runner learns by itself at the end of every run (`invata(...,
  automat=True)`: negative memory on failure, a consolidation *proposal* on a new success — no candidate is written
  automatically), logged as an `invatare` event and a `## Învățare` retro section; `memorie: false` now also stops writing,
  and negative records are written once per run. Metamemory (`metamemorie`: covered / fragile / unconsolidated / gap, with
  a confidence) reaches analysts in the brief. Gap detector (`graf.py lacune`): recurring needs no skill covers, split into
  consolidation candidates and missing competences (SRL 1). Measured generalization: composed runs record uses on new
  tasks (lexical novelty against the skills' origin tasks) and SRL is computed (5 after ≥ 2 successes on new tasks at
  ≥ 80 %, back to 4 on regression); `graf.py biblioteca` shows it. `negative.jsonl` is git-ignored. Eleven new tests fail
  without it; the similarity measures are lexical proxies, not semantic.

### Fixed (review of PR #64)
- Learning uses the run's real outcome: a run with every node approved but rejected by the system critic or the audit
  is recorded as a failure (`_rulare`), not proposed as a skill.
- Content typing: YAML only for `.yaml`/`.yml`, JSON/YAML only with an object or list root (a markdown file starting
  with `Titlu: x` stays text), keys sorted as text (mixed int/str keys no longer crash extraction or validation).
- Composition: no cross-skill edge to a file the consumer's own skill produces; a dependency cycle is refused in
  `compune` with the cycle named.
- Negative memory: the secret/personal-data guard runs before writing; rows with a malformed `negative` field are skipped.
- `srl` guards a missing `noi_folosiri`; the analysis-run flag has its own name (`Rulare.analiza`).

## [0.2.57] - 2026-11-29

### Changed
- README: the run diagram and step 4 now show what 0.2.56 added but the diagram still missed: an external agent out
  of tokens is taken over by Claude, an idle team tab is closed after `tab_inactiv` seconds, and agents rejected
  often or critics rejecting without evidence move down their chains for the next run. Documentation only.

## [0.2.56] - 2026-11-29

Competences are persistent, agents are ephemeral (asked by the user on 2026-11-29: autonomy, memory, learning and
discovery encouraged by concrete acts; a system that builds its own skills, validated before promotion). Code in
`graf/scripts/competente.py`; `graf.py` gets small hooks.

### Added
- Episodic memory: analysts get the similar past runs (result, failed nodes with `cauza`, ignored feedback, the user's
  score) and the matching validated skills; `graf.py memorie "<task>"`; `rulare.memorie: false` turns it off.
- `## Problema reală` is a required section of the requirements report and of the synthesis: whether the request
  solves the problem behind it and what would make it counterproductive.
- Critics learn from their quality: one with at least 5 measured rejections, more than half without evidence
  (`calitate_critic`), moves down the critic chain (`PRAG_CRITIC_FARA_DOVADA`).
- A skill library built by the system: `graf.py competenta` extracts a candidate from a successful run (all nodes
  approved, complete audit, system critic approved), `valideaza_competenta` checks it deterministically (frontmatter,
  no model binding, a check on every node, `valideaza` on the template, checks pass on the example and not all on an
  empty folder, no secrets or personal data), `promoveaza` copies it into `biblioteca/` only with a named human,
  `din_competente` composes validated skills into a new run, and each skill gets its usage statistics at the end of
  such a run (`graf.py biblioteca`).
- An agent whose turn it is but which is already marked out of tokens (grok, codex, qwen, opencode, agy) hands the task
  to Claude (`preluare`), not to the next external agent in the chain; a node with `doar: true` no longer fails then.
- Idle team tabs close: the dispatcher evaluates them every turn and closes one that has been free for more than
  `rulare.tab_inactiv` seconds (default 600; 0 disables), logging `tab_inactiv_inchis`.

### Fixed (independent review of PR #61)
- Fourth round: trust to run a candidate's commands comes from an HMAC signature written by `competenta` with the
  signing key outside the run (`.semnatura`), not from the path, which could be imitated; a critic verdict is one
  atomic delta (two parallel nodes of the same critic no longer mix up the window); episodic memory writes paths
  under the home folder with `~`; the retro lists a critic demoted for its quality.
- Last-commit review: the candidate signature covers every file the checks can see (`.pyc`, `__pycache__`, `.DS_Store`
  included; only the root `.semnatura` is left out) and stays out of the library; `competenta` says when the signing
  key is missing or broken; the old two-step quality deltas are gone (one `verdict` delta per verdict).
- The signature hash is length-prefixed and covers the executable bit; a key that cannot be created leaves the
  candidate unsigned with a message instead of a traceback, and checking a signature never creates a key.
- Third round: validation runs the static checks first and stops there; the candidate's check commands run only when
  they pass, only for a candidate extracted from a run (or with `--ruleaza-comenzi`) and never from an agent started
  by the runner; an unreadable `biblioteca.json` (e.g. a merge conflict) raises instead of being overwritten with one
  skill; `din_competente` refuses a skill without a hash in the registry; approvals enter the critic window, so a
  demoted critic can recover; a broken notes file no longer stops the analysis; promotion keeps the old version
  until the new one is in place.
- Second round: the critic penalty reads a sliding window of the last 10 rejections (a critic that improves leaves
  the penalty) and applies to the critic role only; promotion is refused from an agent started by the runner
  (`INVATARE_OPRIT=1`); OS files (`.DS_Store`, `Thumbs.db`, `__pycache__`) no longer break the library hash; the
  candidate records the run folder with `~` and skips symlinked outputs.
- Episodic memory goes through the secret and personal-data guard before reaching external models; an episode that
  fails is omitted and the omission is stated. Fields from old runs are reduced to one line (no new section can be
  opened), and a broken old run (non-UTF-8 retro, a list as state, non-dict nodes) is skipped instead of stopping
  `graf.py analiza`.
- The library registry is updated under a cross-process lock (4 processes × 15 notes used to keep 20 of 60), usage is
  counted once per run (a `resume` of a finished run no longer counts again), `din_competente` accepts `depinde_de`
  as a string and refuses a skill edited after promotion (hash check), an over-limit example stops the extraction with
  a clear message, and the critic-quality penalty also applies to critics with recent history.

## [0.2.55] - 2026-11-29

Branch `revizie-optimizare`, planned as 0.2.40; its work was never committed and reached `main` at the consolidation of 2026-11-29.

Independent review of the 0.2.39 code, documentation and test suite (branch `revizie-optimizare`, base `b59dc61`).
Every defect below has a `test_bug_*` that fails with an assertion on the base and passes now; the new tests live in
`graf/tests/test_rev_graf_pur.py`, `test_rev_graf_echipa.py`, `test_rev_graf_poarta.py`, `test_rev_verificare.py` and
`tests/test_rev_invatare.py`, `tests/test_rev_livrare.py` (95 new tests, none of the existing ones touched). Nothing was
changed in the zones that PRs #50/#51 rewrite (`ROLURI`, `auto`, `main`, `Rulare.run`, `nod`, `critici`, …).

### Fixed
- `graf.py:randuri_jurnal` decoded the journal strictly: a line cut in the middle of an accented character made
  `resume`, `Rulare.log` and `graf.py lant` raise `UnicodeDecodeError` instead of skipping the half-written line
  (`test_bug_jurnal_rupt_in_mijlocul_unui_caracter_utf8`, `test_bug_jurnal_rupt_in_mijlocul_unui_caracter`).
- `graf.py:norm` now compares NFC-normalised paths, so two parallel nodes writing the same file in NFC and NFD
  (the same file on APFS) are caught (`test_bug_poarta_nu_vede_acelasi_fisier_in_nfc_si_nfd`).
- `graf.py:linie_tui` quotes an executable path with spaces on POSIX (`test_bug_agent_tui_intr_o_cale_cu_spatii_pe_posix`).
- `graf.py:aprobat` reads `Verdict — APROBAT` and `**Verdict**: APROBAT` as approval, as its docstring promises
  (`test_bug_verdict_cu_linie_de_dialog_e_aprobare`, `test_bug_verdict_cu_eticheta_decorata_e_aprobare`).
- `Rulare.marcheaza_epuizat` takes the reset time from the last quota message on screen (five tests,
  `test_bug_ora_de_reset_din_ultimul_mesaj_*`), survives `resets at 24:00` (`test_bug_ora_de_reset_24_00_nu_strica_nodul`)
  and no longer skips an agent for a year because of an old message (`test_bug_data_de_reset_trecuta_nu_ocoleste_agentul_un_an`).
- `Rulare.incredere_codex` creates a missing `~/.codex/config.toml` (`test_bug_codex_fara_config_toml_primeste_folderul_de_incredere`)
  and escapes the project key, so a path with `'` or `"` no longer corrupts the user's TOML
  (`test_bug_cale_cu_apostrof_sau_ghilimele_nu_strica_config_toml`).
- `Rulare.scaneaza_secrete` scans the copy of an isolated node (it skipped everything under `_graf/`, so a secret
  written there reached the run folder) (`test_bug_secret_in_copia_nodului_izolat_e_gasit`).
- `Rulare.fara_izolare` recognises the run folder written as `~/…` or through an alias such as `/private/tmp`
  (`test_bug_verificarea_cu_folderul_rularii_scris_cu_tilda_nu_se_izoleaza`, `test_bug_verificarea_cu_aliasul_folderului_rularii_nu_se_izoleaza`).
- `Rulare.intreaba` no longer fails the node when the question file is missing and no longer hands the builder a
  non-existent answer file (`test_bug_intreaba_fara_fisierul_de_intrebare_nu_darama_nodul`, `test_bug_raspuns_nescris_e_spus_builderului_ca_lipsa`).
- A numeric node `id` (`id: 7`) is refused in a planner fragment and in `graf.yaml` instead of crashing `retro` at the
  end of the run (`test_bug_id_numeric_in_fragment_nu_intra_ca_numar`, `test_bug_id_numeric_in_graf_yaml_nu_darama_rularea`).
- `Rulare.context_graf` copies the nodes under the lock (`test_bug_context_graf_nu_cade_cand_alt_fir_adauga_noduri`);
  `Rulare.instantaneu` reads `protejat` written as a string as one glob (`test_bug_protejat_scris_ca_sir_ocroteste_doar_fisierul_numit`);
  `Rulare.verifica` no longer waits for a grandchild that left the process group (`test_bug_verificarea_oprita_nu_asteapta_un_nepot_iesit_din_grup`);
  `Rulare.text_brief` survives a long one-line brief on Python 3.10–3.13 (`test_bug_brief_lung_de_un_rand_nu_darama_nodul_pe_python_vechi`);
  `Rulare.mermaid` no longer breaks on a node called `end` (`test_bug_nodul_end_nu_strica_diagrama_mermaid`).
- `verificare.py`: a generator `test_*`, a `unittest.TestCase` not named `Test*`, and a `@given` property no longer pass
  or fail wrongly (`test_bug_proprietate_generator_nu_trece_pe_gol`, `test_bug_proprietate_unittest_cu_alt_nume_nu_trece_pe_gol`,
  `test_bug_proprietate_cu_decorator_care_da_argumentele_se_ruleaza`); JS mutants skip regex literals and shifts
  (`test_bug_mutatie_in_regex_js_nu_se_genereaza`, `test_bug_mutatii_js_nu_rup_regex_pe_rand_nou_nici_deplasari`);
  `graf.py mutanti` exits non-zero when no mutant ran (`test_bug_comanda_mutanti_fara_niciun_mutant_nu_iese_0`).
- `audit.py`: the gate must be passed at the approved iteration (`test_bug_poarta_trebuie_sa_fie_a_iteratiei_aprobate`);
  the npm licence is escaped in `responsabilitate.md` (`test_bug_licenta_din_node_modules_nu_injecteaza_randuri_in_responsabilitate`).
- `bench.py:cheie_semver` orders `0.2.10+3` above `0.2.9` (`test_bug_versiunile_cu_sufix_plus_se_ordoneaza_dupa_numere`).
- `livrare.py`: the large-file guard finds names with diacritics (`git ls-files -z`)
  (`test_bug_fisier_mare_cu_nume_cu_diacritice_e_gasit`), refuses a `--zip` that is a file before the merge
  (`test_bug_arhiva_peste_un_fisier_existent_e_refuzata_inainte_de_merge`), and the secret guard reads the diff with
  `--no-color --no-ext-diff`, so a coloured or external diff no longer hides a key
  (`test_bug_secret_in_diff_e_gasit_si_cu_diff_colorat_sau_extern`).
- `hook_stop.py`: a lone UTF-16 surrogate in a human message no longer stops the Stop hook for the whole session
  (`test_bug_surogat_izolat_opreste_hookul_stop`); `superboris_hook.py`: unclosed `<cross-session-message` and
  `<system-reminder` tags are filtered in linear time (`test_bug_cross_session_neinchis_e_patratic`,
  `test_bug_deschideri_fara_eticheta_patratice`), and the word no longer activates inside a Windows path or braces
  (`test_bug_cale_windows_si_acolade_nu_activeaza`, same pattern in `hooks/register.ts` and `register.js`).

### Changed
- Cleaned: unused imports and variables (ruff F) in `verificare.py`, `invatare.py` and seven existing test files; the
  dead function `invatare.py:_dupa` was removed.
- `hook_prompt.py` and `hook_start.py` are now run as processes by the tests (coverage 66 → 97% and 76 → 90%);
  `livrare.py` goes from 30% to over 70% with a fake git/gh (`tests/test_rev_livrare.py`).
- Suite speed: median of three runs 53 s → 38 s (quiet machine). Virtual-time polling no longer sleeps 0.5 ms
  per step, trivial gates in the `m` fixture run in-process, `lake build` runs once per test module and the `.lean`
  files are checked in parallel, the lock and barrier waits in `test_invatare_graf.py` are short, `install.sh` tests
  probe `uv` once. No assertion was removed or weakened; the real 3 s timeout test is untouched.

### Documentation
- `CLAUDE.md`: the full suite takes ~38 s (was “~10 s; ~50 s with Lean”); `graf.py reguli` exits 2 when a rules file
  needs consolidation; `bench compara` exits 0/1/2.
- `graf/SKILL.md`: without `rulare.workspace` and `HERDR_WORKSPACE_ID` the runner refuses to start (it never picks
  `w16`); Claude is first in every chain since 27.11; `invatare/SKILL.md`: the repair proposal comes after 5
  sessions, not 10; `superboris/SKILL.md`: the team defaults to `claude-sonnet` and `claude`, and the plan critics
  follow `politica.critic_alt_model`.
- `docs/ANALIZA.md`: new v0.2.40 section (findings table, R9 table of external calls, command table, suite times) and
  §5 “Ce a rămas” brought up to date.

## [0.2.54] - 2026-11-29

The `articole-orchestrare` branch (2026-11-28), which had no PR: the plan drawn from 30 papers on agent orchestration
and the first deterministic items from it.

### Added
- `docs/PLAN_articole_2026-11-28.md` (what each paper brings, what is already in superboris, proposals P0–P2) and the
  sources in `docs/REFERINTE.md` §6.
- `graf.py bench run --repeta N` (each task N times, with a noise threshold in `compara`) and `graf.py bench ablatie`
  (the same tasks with one component switched off: critic, formal, mutants, Meta, escalation).
- The `calitate_critic` metric in `stare_agenti.json` (approvals, rejections, rejections without evidence, approvals
  contradicted by another critic of the same iteration) and its section in `retro.md`; a metric, not a gate.
- `valideaza`: coverage of the analysis requirements `R<n>` by nodes and a non-vacuity linter for `verificare`
  commands; the retro gets an „Evaluabilitate” section (requirements covered by a deterministic check vs only a critic).

## [0.2.53] - 2026-11-29

PR #50, planned as 0.2.36.

Four guards from an external review of the method (security, privacy, human control), on top of 0.2.35
(`orchestrare-adaptiva`, #48). The open branch `verificare-automata` (#45) also claims 0.2.35 and needs a new number.

### Added
- `rulare.verificare_obligatorie` (default false): every work node (`mecanic`, `cod`, `continut`) needs `verificare`
  or a non-empty `fara_verificare: "<reason>"`; checked by `valideaza` (graph and planner fragments), at start and on
  nodes added or rewritten by the Meta-Agent. Reasons go to the log and to `retro.md`.
- `rulare.iesiri_stricte` (default false): a write outside `iesiri` rejects the node without a critic, always in an
  isolated copy and in the shared folder only when no unrelated node ran there in the node's time window; otherwise
  it is reported to the critics as before, with `scriere_in_afara_nerespinsa` and the reason.
- `rulare.aprobare_meta` (default: on when graph approval is on, so off under `auto`): Meta-Agent changes beyond the
  approved plan (new nodes, agents outside the plan, changed `iesiri`/`protejat`/`verificare`) stop the run with
  exit 3; `resume` approves, the new `graf.py respinge_meta <graf.yaml> ["reason"]` rejects and feeds the refusal
  back to the Meta-Agent. `retro.md` always lists the differences from the approved plan, also under `auto`.
- Personal-data check next to the secret check: `analiza`, `run`, `resume` and `auto` refuse to start when the task
  or context contain a Romanian CNP with a valid check digit, a valid IBAN (mod-97), an email or a Romanian phone
  number; the message names the type with a masked value. Bypass: `rulare.permite_date_personale: true`
  (`auto --permite-date-personale`).
- Sandbox: codex starts with `-c sandbox_workspace_write.network_access=false`, which overrides `network_access = true`
  in `~/.codex/config.toml` (the cause of the open network seen on 24.11). Official key; not yet probed live with the
  agent (codex quota was exhausted). agy's sandbox has no network by default, but `command(...)` rules in the user's
  `permissions.allow` run outside it (documented, the user's settings are not touched).

### Fixed (independent review of PR #50)
- Personal-data guard: dates and times (`03.12.2026 10:00`) and digits glued to other digits are no longer phone
  numbers; SSH-style `user@host:path`, version-like domains and `git@host` are no longer emails; the CNP also checks
  birth date and county (01-48, 51, 52), cutting timestamp false positives from ~10% to ~0.2%;
  `permite_date_personale` must be a boolean; node briefs are scanned at run start, `intrari` files are not.
- Meta-Agent approval: planner nodes join the authorised plan (and the retro baseline) once the human approves the
  graph, so ordinary Meta repairs on them no longer stop the run; the guard also covers a changed `tip`, a lowered
  `critic`, new or changed `fara_verificare`, dropped `doar`, re-enabled `escaladare` and changed `cvorum`; an
  approved change that fails to apply goes back to the Meta-Agent and into `retro.md`; `aprobare_meta` must be a
  boolean.
- `verificare_obligatorie`: an exempt type (`planner`, `analiza`, `judecata`, `critic`, `meta`) is exempt only while
  its `iesiri` are inside `_graf`, closing the `tip: judecata` bypass.
- `iesiri_stricte`: files written by the node's own `verificare` command, or by the empty-output check of 0.2.35, are
  not the builder's; the rejection message asks to delete only new files and to restore existing ones
  (`git checkout -- <f>` in a git folder), and a tracked file identical to HEAD no longer counts; the `izolat` mark
  is cleared when a node restarts in the shared folder.
- Merge with 0.2.35: files written by the empty-output check before the builder no longer count as the builder's
  under `iesiri_stricte`.

### Added (formal verification)
- `graf/lean/`: Lean 4 models (core only, no Mathlib) of `verificare_obligatorie`, `iesiri_stricte`, the Meta
  approval guard and the CNP/IBAN detector, with theorems proved without `sorry`/`admit`/custom axioms
  (non-escalation of Meta changes over any sequence of interventions, no wrong-node rejection in the shared folder,
  verification artefacts never blamed on the builder, IBAN single-digit and adjacent-transposition detection, exact
  CNP check-digit blind spots, CNP false-positive density ≈ 0.18 %). Generators write test vectors to
  `graf/lean/vectori/` (≤ 250 KB each); `graf/tests/test_lean_{date,meta,graf}.py` require `graf.py` to give the
  model's verdict on every case, offline; `graf/tests/test_lean_garzi.py` rejects holes and, with `SUPERBORIS_LEAN=1`,
  rebuilds the project and compares the committed vectors.

### Fixed (found by the Lean models and the second independent review of PR #50)
- `iesiri_stricte`: `final` left over when a node restarts (a running node looked finished); `start` kept to the
  second (a file written just before the node started was blamed on it); artefacts of a failed verification; the
  20-file cap applied before the git filter; a stray file committed by the builder passed as „restored” (now compared
  with the commit at node start); a builder file rewritten by the verification command passed as an artefact.
- Meta guard: authorised agents are a set that only grows (an approval no longer drops agents and raises false
  alarms); removing a `depinde_de` entry needs approval; `escaladare` needs approval only when the action re-enables
  it; `aplica_meta` is atomic (`[reia b, sterge b]` used to leave the graph half-applied and hang the run), and
  `null` where a list is expected is a clear `ValueError`; briefs added during the run (planner fragments, Meta
  `adauga`/`imparte`/`reia`/`modifica`) are scanned for personal data.
- Personal-data guard: IBAN in lower or mixed case is detected; check digits 02–98 and the per-country length from
  the SWIFT IBAN Registry (Release 99, via Wikipedia, cross-checked with schwifty) are required, so hex identifiers no
  longer match; text is normalised before matching (Unicode spaces and digits, invisible characters), phone numbers
  with `.`/`-`/`/`, brackets or `(0)` and grouped CNPs are caught, email accepts IDN domains.

## [0.2.52] - 2026-11-29

PR #51, planned as 0.2.37.

From the run logs, not from the papers: across the 25 main run logs (`_graf/log/evenimente.jsonl` in `~/Downloads`,
1387 events on 27.11.2026; the 10 analysis logs under `_graf/analiza/log` left out), `verificare_picata` appears 4
times and `critic_modificari` 64 times, so the loop that burns builders is at the critic. In three runs the same
critic rejected the same thing two or three times in a row with the automated check passing, every rejection
escalated to a new builder, and in the clearest case (Robot_FiveBar, node `cad`) Meta then found the work correct.
0.2.36 belongs to the parallel branch `garzi-securitate`.

### Added
- Repeated-objection guard (`obiectie_repetata`), on nodes with a real `verificare` (not one that also passed on an
  empty folder): when the same critic agent, on the same critic seat, rejects a second time in a row with the same
  objection (Jaccard ≥ 0.40 over its anchors: backticked spans and file paths, checklist `R… DA` lines left out, at
  least 3 anchors each), the runner asks a different critic for a second opinion (`a_doua_opinie`, brief and answer
  in `<node>.opinie<k>.<nr>.md`, its own checklist) instead of escalating another builder. The judge is never one of
  the node's rejected builders or a critic of the round, sees both rejections (the same files can carry a new
  problem) and says on a line of its own, after the checklist, whether the objection is founded. Approved: that seat counts as approved.
  Founded: the objection reaches the builder with both texts and never asks again. Unfounded but another problem:
  the builder gets only the judge's finding. Two different critics saying the same thing, an objection that changed,
  a failed verification in between, no other critic or no answer leave the loop as before. Events carry the
  critic, the similarity, the verdict and `motiv`, never the critic's text. In memory only.

### Changed
- Cost: one critic call (2–7 min in the logs) when the guard fires, against a builder attempt (14–55 min) and, at
  the end of the chain, a Meta step. Replayed over the 25 logs, it fires on exactly the three repeated objections
  (similarity 0.50–0.60) and on none of the 16 other pairs in the logs (at most 0.31).
- Tests: the fake herdr answers `<node>.opinie<k>.<nr>.md` briefs from `opinii` (default `APROBAT`, `None` writes
  no answer), and `critici["<node>.critic<k>"]` scripts a single critic seat.

### Fixed (independent review of PR #51: a fresh Claude subagent and agy on Gemini 4 Neon)
- The anchor extractor took every backtick span first and filters by length afterwards (a two-letter `D4` paired
  the wrong backticks and turned prose into anchors), looks for paths only outside spans (`build/prev/p01.png` also
  gave `prev/p01.png`, so two paths passed the 3-anchor floor), keeps the rest of the verdict line, reads
  upper-case extensions and file names before a full stop, and drops checklist `DA` lines in tables, numbered lists,
  with a backticked id or in lower case.
- The second opinion skips the node's rejected builders, uses its own checklist, gets the critic texts without
  ``` lines (a cut open block swallowed the brief's rules), runs only on nodes with a real verification, is not
  asked when another seat has no critic, asks once when no critic is available, reports a missing answer as
  `fara_raspuns` instead of a confirmation, and an overruled objection that comes back asks again.
- Second review round: the judge's label is read from its header only, an empty answer counts as `fara_raspuns`,
  an exception in the judge leaves the loop as before, the judge gets only the two rejections (marked as data), and
  code spans are read as in Markdown (empty and double-backtick spans, absolute paths, multi-dot file names).
- Third review round: a security objection (NIS2, secrets, tokens, injection) never gets a second opinion, since the
  critic brief makes it `MODIFICARI` regardless; the judge's label is any line that starts with it (after the
  checklist, bold allowed); `APROBAT` with `OBIECȚIA: ÎNTEMEIATĂ` keeps the objection; a judge from the builder's
  family is logged as `critic_aceeasi_familie`; the extractor reads the first 20 000 characters.
- Fourth review round: the checklist filter had three adjacent `\s*` and backtracked cubically (1500 spaces took
  4.4 s with the GIL held, enough to freeze the runner); lines are now stripped, cut at 300 characters and matched
  by a prefix with bounded repeats (20 000 spaces: 3 ms). The security list covers the six categories of the critic
  brief (`shell=True`, XSS, TLS, privileges, unpinned packages, data sent out, disabled checks), and `~~~` fences
  are stripped too. A new problem on the same files can still reach the threshold; the judge sees both texts.
- Fifth review round: a judge's `APROBAT` overrules the objection only with `OBIECȚIA: NEÎNTEMEIATĂ` (without the
  label the objection stays), and a security objection that skips the second opinion is logged as
  `obiectie_repetata` with `a_doua_opinie: false`.
- Sixth review round: the security check (`obiectie_de_securitate`) reads the rejection without its checklist
  lines, since the brief puts security questions there and almost every answer has an `R4 DA — no secrets` line
  (which switched the guard off in practice), and its stems have word boundaries (`tokens.py`, `secrets.py` or
  a test sandbox are not security).
- Review by agy on the round-5 commit: the previous rejection counts for security too (a security objection
  reworded without the keyword stays with the critic), a judge's own tab is closed when it fails after starting,
  an `APROBAT` that is not accepted reaches the builder as the critic's objection alone (it was shown as a
  confirmation), and the judge gets the rejections without checklist lines, so a long checklist no longer pushes
  the objection past the 3000-character cut.

## [0.2.51] - 2026-11-29

PR #57, planned as 0.2.44.

### Changed
- Meta-Agent interventions run in parallel. The Meta lock now covers only the budget allocation and the application of a decision, not the agent's turn: before, it held the whole turn, so the routine reviews after each approved node queued one behind another (four of 10–27 min each in the `freecad-mcp-securitate` run), and the downstream nodes of one node also waited for the reviews of unrelated nodes. A downstream node still waits for the review of its own node, so Meta can still correct it before it starts (the three findings that mattered in that run did exactly that). File names come from a counter that only grows (`id_meta`), so parallel interventions never share files.

## [0.2.50] - 2026-11-29

PR #55, planned as 0.2.43; it reached `main` inside PR #57, which was built on it.

From the `freecad-mcp-securitate` run (2026-11-28), where these four defects cost iterations, an Opus escalation each and a crash at the end.

### Fixed
- A critic that writes only its GATA marker, with no verdict file, is replaced once by another agent (`critic_fara_verdict` in the log) instead of being read as MODIFICARI. Before, `agy~gpt-oss-120b-medium` did this and the node escalated, and could reach `max_iter`, for the critic's fault. Two critics in a row without a verdict still count as MODIFICARI.
- An edit in `graf.yaml` now wins over a node that Meta added during the run (`adauga`, `imparte`), as it already did for yaml nodes Meta rewrote. Before, the Meta version silently kept running (the `escapare_a/b/c` dependencies in that run).
- The retro no longer crashes on an agent whose `epuizat_pana` is `null` in `stare_agenti.json`; the run used to end with exit 1 after every node and the system critic had approved.

### Added
- `descoperire.exclude` in `agenti.yaml`: regex patterns for discovered models that never enter a chain. `gpt-oss` is excluded (decided by the user on 2026-11-28: as a critic it wrote GATA without a verdict and rejected tests that existed). `graf.py modele` lists them under `excluse`.

## [0.2.49] - 2026-11-29

### Changed
- README, „Cum decurge o rulare”: the flow diagram brought up to `main` (v0.2.42). It now shows the analysis skipped for small tasks, the planner rules, the probed verifications and `graf.py valideaza`, no approval stop with `superboris auto`, the handover when a builder runs out of quota, the Meta-Agent between nodes (after an approved or failed node, including the repeated-error guard), the system critic's rejection going back to the Meta-Agent, the auditor agent, and your rating next to the signature. Shorter labels so GitHub does not wrap them.

## [0.2.48] - 2026-11-29

0.2.43 and 0.2.44 are reserved for PRs #55 and #57; PR #58 moves from 0.2.45 to 0.2.47, since PR #59 shipped 0.2.46.

### Fixed
From the external repository review (`REPOSITORY_REVIEW.md`, branch `codex/repository-review`, findings 1–3):
- A tail truncated between runs no longer disappears on `resume`. The first log write of a run checks the saved
  anchor before the next save replaces it; a mismatch is kept in `stare.json` (`jurnal_rupt`) and logged as
  `jurnal_rupt`, and both `graf.py lant` and the audit report it from then on. Lines written after the last save by a
  killed runner still leave the anchor valid.
- The audit binds approval to the gate: the last passing gate must belong to the approved iteration, and its output
  hashes must equal the approved ones. A consistent forged journal with either mismatch used to return `complet: true`.
- A file named in `iesiri` (not a folder or pattern, inside the run folder, outside `_graf` and tool folders) that is
  missing or unreadable at approval makes the audit incomplete; it used to pass because only existing files were hashed.

## [0.2.47] - 2026-11-29

0.2.43 and 0.2.44 are reserved for PRs #55 and #57. Planned as 0.2.45; shipped as 0.2.47 because PR #59 took 0.2.46.

### Added
- Two module-shaped bench tasks, `tva_py` (a VAT report from a Romanian-format CSV) and `plan_py` (dependency
  scheduling on single-task resources), each a `teste_<modul>` → `<modul>` graph whose briefs embed the task's
  `SPEC.md` verbatim. Their hidden gates were checked against a reference solution (passes) and 12 plausible wrong
  variants (each fails on its own trap): banker's rounding, missing thousands separator, logical line numbers, unread
  BOM, exit 1, unquoted split, fixed header order, missing tie-break, rank = duration, resource busy at release,
  cycle without downstream tasks, `True` as a duration.
- Single-agent baseline (2026-11-28): codex `gpt-6.2-sol` alone, given every brief of the graph, passed both gates
  3 of 3 (65–80 s). The tasks therefore measure the graph's cost on module work a single agent can do; they do not
  show where the graph adds value. The graph side is not measured yet (`bench run` needs a herdr pane).


## [0.2.46] - 2026-11-28

### Changed
- Index journal events by node during audit generation to avoid repeated full-journal scans.


## [0.2.42] - 2026-11-28

0.2.40 and 0.2.41 are reserved for the work on the `revizie-optimizare` branch; 0.2.36 and 0.2.37 for PRs #50 and #51.

### Added
- A learned planner rule (`graf/templates/reguli_planner.md`, from the `fivebar_calcul` run of 2026-11-28, PR #53): when several nodes write into one namespace (LaTeX macros, ids, shared keys), each producer's gate checks uniqueness across all generated files.

### Changed
- `reguli_planner.md` consolidated with `/curata-reguli` (8 rules, ~2300 → ~1500 tokens, so `graf.py reguli` exits 0 again): the namespace rule joined „Teste protejate”, the web part of „Teste de acceptare” became its own „Web” rule, wording and signatures shortened. Three requirements removed with their reason: the critic being another model than the builder (enforced by `Rulare.familii_critic` and the critic's `exclude`), the Windows/Git Bash note (injected into briefs by `pe_windows()`), and `aprobare: true` stopping only after plan review (the `graf/SKILL.md` template sets `revizie_plan: true` together with `aprobare: true`).


## [0.2.39] - 2026-11-27

Taken over from the Windows session at the user's request. Planned as 0.2.31, then 0.2.33, 0.2.35 and 0.2.36;
shipped as 0.2.39 because 0.2.32 (PR #43), 0.2.34 (PR #46) and 0.2.35
(PR #48) reached `main` first, so 0.2.31 and 0.2.33 are skipped. The audit also checks the 0.2.32 hash chain of `log/evenimente.jsonl` (`verifica_lant`).

Automatic verification agents, asked by the user on 2026-11-27 ("formal verification, automated testing, decision
audit and legal accountability, in the superboris architecture"): by 2028 the bottleneck moves from generation to
verification. Each layer has a deterministic part in the runner, which cannot be argued with, and an agent part
from outside the builder. New code lives in `graf/scripts/verificare.py` and `graf/scripts/audit.py`; `graf.py`
only gets small hooks (after the gate, at the end of the run, in the retro).

### Added
- **Formal verification (`formal`).** On by default for `cod` nodes with Python or JS outputs (`formal: false`
  turns it off, `rulare.formal: false` turns off the default). After the gate, a formal verifier (the `critic`
  chain, another agent than the builder) writes invariants, pre- and postconditions in
  `_graf/formal/<node>/proprietati.md` and encodes them as `test_prop_*.py` (hypothesis or z3 when installed,
  otherwise a seeded stdlib generator). The runner runs them plus the static analysis it finds (mypy or pyright,
  reported only; a syntax error from `py_compile` or `node --check` rejects); a failing property rejects the work
  with the counterexample in the feedback. Properties are frozen at approval (`.inghetat/`): a relaxed one is restored and rejected.
  `graf.py formal <graf.yaml> <node>` runs the same check.
- **Mutation testing (`mutanti`).** On by default for `teste_*` nodes and `cod` nodes with tests. Operator-level
  mutants (`+`/`-`, `<`/`<=`, `==`/`!=`, `and`/`or`, `True`/`False`, a removed `return`, a constant +1; `ast` for
  Python, a small tokenizer for JS) of the node's code outputs and its ancestors' are run against the node's
  verification in parallel, in temporary copies. Below `mutanti: {prag: 0.8, max: 40}` the node is rejected with
  the surviving mutants (file:line, mutation). `graf.py mutanti <graf.yaml> <node>`.
- **Decision audit.** At the end of a run `_graf/audit.json` and `audit.md` list, in order, every routing decision
  with its reason (`start` events now carry `rutare`: chain position, Claude takeover, skipped agents and why),
  every verification (command, exit code, duration, sha256 of the outputs at that moment: new `poarta` event),
  every critic verdict with its file, Meta-Agent plan diffs (`meta_plan`), human approvals (`aprobare_umana` on
  `resume` after exit 3) and the rule files applied. `graf.py audit <graf.yaml>` checks completeness: every approved
  node needs a start, a passed gate, an approving critic or a declared `critic: 0` (`critic_0` event), an approval
  with output hashes, and files equal to what was approved. **A run only exits 0 with a complete audit.** An auditor
  agent (the `judecata` chain, another agent than the builders; `rulare.auditor: false` turns it off) reads
  `audit.md` and reports anomalies in `raspunsuri/_audit.md`; they appear in the retro and do not block.
- **Accountability document.** `_graf/responsabilitate.md` and `.json`, generated at the end: for each deliverable
  its sha256, who produced it (agent, model, provider, payment type), the requirements it covers (`cerinte:` on the
  node or `R1`-style ids in its brief) and the evidence, the licenses of declared dependencies (local pip / npm
  metadata; unknown is flagged), the secret scanner result, GDPR signals (e-mail, phone, valid CNP; heuristic and
  local) and an AI-generated-content statement in the spirit of AI Act art. 50. The system critic is pointed at it.
  `graf.py semneaza <graf.yaml> "<name or role>"` records the human acceptance (who, when, accepted hashes);
  `graf.py responsabilitate <graf.yaml>` exits 0 only with a complete audit and a signature that still covers the
  files. Delivering a run result requires it (`.claude/commands/livrare.md`, `graf/SKILL.md`).

### Changed
- The critic texts (critic brief, `graf/SKILL.md`, README, the comment in `graf/agenti.yaml`) follow
  `politica.critic_alt_model`: the critic is another model than the builder, from another family only when the policy
  is false.
- A rejection from `formal` or `mutanti` counts as a failed verification for the repeated-error guard of 0.2.35: two
  identical rejections in a row send the node to Meta instead of spending all of `max_iter`.
- `Rulare.verifica` takes an optional `cwd` and `timeout` (used by the mutants).
- The test harness (`conftest.py`) turns the agent parts off by default, like `critic_final`; the new tests turn
  them on.

### Fixed (independent review of PR #45)
- Mutants go only into the node's own code and, for a `teste_*` node, its direct dependencies (`depinde_de`), not indirect ancestors: a
  correct test node was rejected for code it has no reason to cover. Constants in keyword arguments
  (`exist_ok=True`, `flush=True`) are not mutated (equivalent mutants nobody can kill).
- Mutants are skipped, with the reason logged (`mutanti_sariti`), when the verification uses the run folder's absolute
  path (every mutant would test the original code) or the folder has `node_modules`, `.venv` or `venv`.
- A run started before this version and resumed after it no longer exits with 2: approvals before the first
  `pornire` marked `audit: 1` are warnings (`avertismente`), not problems.
- A Meta `reia`/`modifica`/`imparte` that changes a node's brief, outputs, `cerinte` or `protejat` (or removes and re-adds it) removes its frozen formal properties, after the
  whole action list is validated (a rejected list leaves them alone).
- `graf.py semneaza` refuses while the run has no `final`, and no longer writes to `log/evenimente.jsonl` (another
  process would fork the hash chain); signatures come into the audit chronology from `semnaturi.json`.

### Fixed (second review round of PR #45)
- Formal properties are frozen as soon as the verifier writes them, with their sha256 in the log: a builder that
  relaxed `test_prop_*.py` before approval (the path is in the counterexample's traceback) got wrong code approved;
  a frozen copy changed together with the original is caught by its hash.
- Static analysis rejects only syntax errors (`py_compile`, `node --check`); mypy or pyright only report: pyright
  without the project's configuration rejected correct code (missing imports, optional members).
- Mutants are built only for the sampled sites, by changing the node in place and re-printing only the top-level
  statement that holds it: a 4,500-line file took over a minute before the first mutant ran, now about half a second.
- A failed copy for one mutant (a file another node deleted) marks that mutant as not run instead of failing the node;
  the verification is first run on an unmutated copy, and mutants are skipped when it fails there (e.g. it needs
  `.git`), instead of counting every mutant as killed.
- The Git Bash form of the run folder path (`/c/Users/...`) also skips mutants; only inert keyword flags keep their
  constants (`reverse=`, `ndigits=` are mutated again); a `teste_*` node with nothing to mutate logs
  `mutanti_fara_cod`; a `cod` node with its own tests is judged on its own code only.
- `imparte` and a `cerinte` change unfreeze properties too; `resume` clears `final`, so `semneaza` waits for the new
  end; outputs of nodes approved before the audit existed get their current hashes, marked `vechi`, and enter the
  accountability document and the signature.
- The audit checks that the approving critic is from the approved iteration, lists the new verification events, runs
  in linear time on large logs, survives an auditor exception (`audit_eroare`, exit 2, retro still written) and reads
  `FĂRĂ_ANOMALII` with diacritics.

### Fixed (third review round of PR #45)
- Properties count only when the log has `formal_scris` after the last `formal_dezghetat`: a builder that wrote its
  own `test_prop_*.py` first kept the formal verifier from running. A deleted `.inghetat/` is rebuilt only from
  originals that still have the logged hashes, otherwise the work is rejected.
- Properties run with `python -I` and the work folder appended to `sys.path`: a `sitecustomize.py` or `random.py`
  left by the builder no longer decides the result.
- `mutanti.fisiere` entries that are absolute or leave the work folder are dropped (they mutated the original file).
- Source lines are split as `ast` counts them, not with `splitlines` (a form feed shifted every later mutant).
- The accountability draft for the system critic no longer stops the run on an exception (`audit_eroare`).
- Fourth review round: the formal verifier is called once per node, so properties deleted by the builder are restored
  and the work rejected (a new verifier, possibly the previous builder, used to write fresh ones); a verifier that
  writes no `test_prop_*.py` gives `formal_fara_proprietati`, not `formal_trecut`, and the audit shows it as a warning
  instead of evidence; hypothesis and z3 are looked up under `python -I`, like the properties, and the work folder
  comes first on `sys.path` (a deliverable `calendar.py` was shadowed by the standard library), with `random`,
  hypothesis and z3 loaded beforehand; mutants are skipped for a work folder above 200 MB, for files reached through a
  symbolic link (the mutant was written into the original), and by `graf.py mutanti` under the same rules as the
  runner; a skipped mutation layer is an audit warning; the gate's exit code is read after the command, not from it
  (`|| (exit 1)`); `protejat` changes and a node deleted and added back unfreeze its properties; `check=`, `text=` and
  `capture_output=` constants are mutated.

### Fixed (round 5 of the independent review, six reviewers in parallel)
- The human signature could be forged by any agent writing `_graf/semnaturi.json` with any name. It now carries an
  HMAC-SHA256 over the signer, the OS user, time, deliverable hashes, the log's last hash, the hash of `audit.json`
  (informative) and whether the audit was complete, with a key
  kept outside the run folder (`~/.claude/superboris/semnatura.key`, 0600); `responsabilitate` accepts it only with
  a valid HMAC, matching hashes, a log hash that is still a line of the current chain (the log may have grown) and
  a complete audit at signing time; a later `audit.json` is not compared. Only signatures with a valid HMAC enter
  the audit timeline. `cine` is
  validated, a corrupt `semnaturi.json` is an error, and a signature over zero deliverables is not valid. Limit: an
  unsandboxed agent with the user's rights can read the key; full assurance needs signing off the machine (GPG).
- Formal properties could pass vacuously: a pytest-style file without `__main__` exited 0 without running anything,
  and builder code calling `os._exit(0)` ended the property before its assertions. A property now passes only with
  exit 0 and a marker, unique to each property file, printed after the module ran and after every module-level
  `test_*` function was called; a file with no test construct at all (no `assert`, `raise`, exit call or `test_*`)
  is rejected, while a trivial `assert True` still passes. A verifier
  that wrote only `proprietati.md` no longer counts as having written properties.
- Properties, static analysis and the tools they start run with an environment stripped of variables whose names look
  like keys and tokens (by name only); mutants run through the node's verification, with the full environment. The
  per-run marker stops accidental vacuous passes, not a builder that deliberately reads it (same user, no sandbox).
  `Test*` classes and `async def test_*` defined at module level (also under `if`/`try`), and module-level `test_*`
  functions with parameters that have no default, are rejected (they would not run).
- Personal data in the responsibility document is masked (file and line kept); text from the log or the CLI is
  neutralised for markdown; an audit with approved nodes but no audit boundary warns.
- Symlinks in the frozen properties folder are restored or counted as changed; mutants touch only code files.


## [0.2.38] - 2026-11-27

Asked by the user: verify the runner's deterministic logic with Lean. 0.2.36 and 0.2.37 are taken by the parallel
PRs #50 and #51.

### Added
- `lean/`: a Lean 4 project (no Mathlib) with machine-checked proofs about a model of the runner. On any path `trece`
  accepts from a node created in `asteapta` (a `stare.json` edited by hand is outside the model), a node reaches `aprobat` only after passing through `ruleaza` since its last `asteapta`; with `cvorum`, a
  node never starts while a dependency is still pending, starts when all are approved, and is blocked only when, at the
  moment of the decision, the quorum can no longer be reached; `deblocheaza` and the dispatcher agree; a log written by `log` passes
  `verifica_lant`, any single modified line but the last breaks the chain, and the anchor `(n, h)` catches any single line replaced up
  to the n-th (a log intact up to the anchor passes). Proven limits: the last line without the anchor, and lines written after the last save. The hash is not
  assumed injective (no real hash is); each theorem needs only that the new line does not collide with the replaced
  one. Spec theorems pin the generated `TRANZITII` and `PENDING` tables; without `cvorum`, a node is blocked exactly
  when a dependency failed or is blocked, and with or without it a node waits only while a dependency is pending. The 21
  key theorems use at most the `propext` and `Quot.sound` axioms.
- The model is tied to the code four ways (`tests/test_lean.py`): `lean/genereaza.py` writes `TRANZITII` and `PENDING`
  into `Generat.lean` from `graf.py`, and the test fails if it falls behind; a source check requires the dispatcher and
  `deblocheaza` to use the result of `decizie_dependente`, and behavioural tests require `deblocheaza` and
  `verifica_lant` to act as the theorems say; a differential test compares the Lean model with `Rulare.trece` and
  `decizie_dependente` on all 36 state pairs and 1295 small dependency cases; perturbing each model (an unsafe
  transition, a quorum that does not wait, a chain check that ignores `prev`) must break exactly that module's proof.
  The Lean checks run only where Lean is installed (skipped in CI): without `lake`, a green suite contains no proof;
  the table sync, the source check and the behavioural tests always run.
- Known runner limit, written down by the review and left for a separate fix: if the tail of the log is cut while the
  runner is stopped, `resume` continues the chain from the file and `salveaza` rewrites the anchor, after which
  `graf.py lant` reports an intact chain.

### Changed
- The dispatcher's decision for a waiting node is now one pure function, `decizie_dependente(deps, k)`, used both by the
  dispatcher and by `deblocheaza` (same behaviour, one place to model).


## [0.2.35] - 2026-11-27

Adaptive orchestration, from 30 MDPI papers on AI-agent workflows and adaptive orchestration read by Claude
(`surse/SINTEZA.md` in the run folder): three small loop guards with the best evidence-to-cost ratio, no new routing.
0.2.33 belongs to the parallel branch `verificare-automata`, which also logs the routing rationale on `start`.

### Added
- Builder history (`text_istoric_builder`): from the third attempt on, after two rejections, the builder brief's
  feedback ends with `## Încercări anterioare ale nodului`, one entry per rejected attempt (agent, kind of failure,
  first 15 lines of its feedback), at most 3 entries and 3000 characters, trimmed from the front. The second attempt's
  brief keeps only the current feedback, as before (a single entry would repeat it). Kept in memory only.
- Repeated-error guard (`amprenta_eroare`): two failed verifications in a row with the same fingerprint (paths,
  memory addresses, dated timestamps and durations normalised, whitespace and case too; counts, line numbers and
  compared values are kept; SHA-256) stop the loop with one `eroare_repetata` event (fingerprint and
  `motiv`, never the raw output) and send the node down the usual failure path to Meta, with `ultim_feedback`
  prefixed by the diagnosis. Any other outcome (critic rejection, protected file, secret, fragment, approval) resets it.
- Vacuous-verification check (`verificare_pe_gol`), opt-in with `rulare.verificare_pe_gol: true`: once, on a node's
  first attempt, if it has `verificare` and
  `iesiri` but no file matches them (globs and folders count), the verification runs before the builder. If it passes,
  a `verificare_trece_pe_gol` event is logged and every critic brief of the node gets a note to judge the outputs
  themselves. Nothing is rejected.

### Changed
- `Rulare.nod` only gains hooks for the three guards; no new keys in `stare.json` or `stare_agenti.json`.
- Cost: with `verificare_pe_gol: true`, a node's verification runs once more, before the builder (a slow
  verification or one with side effects pays it once per node); off by default for that reason. A repeated error from two different agents
  also stops the loop: the same failure on a stronger model is the clearest sign the cause is the spec or the
  environment, and Meta gets the node.

### Fixed (independent review of PR #48)
- The error fingerprint no longer treats a builder making progress as a repeated error („3 failed, 7 passed” and
  „1 failed, 9 passed” were the same fingerprint); what is normalised was narrowed in later rounds, see below. An empty
  root no longer spreads `<DIR>` between every character.
- The vacuous-verification check runs before the protected-files snapshot: a verification that writes a protected file
  was blamed on the builder at its first attempt.
- Second review round: decimals and `:N` are normalised only as durations with a unit and as `file.ext:line`, so
  `"failed":3` and `"failed":1` or `coverage 61.2%` and `79.9%` differ; the guard skips a verification that printed
  nothing (two silent failures can have different causes) and nodes with `escaladare: false` (they fix their own
  output on the same agent, like the analysts).
- Third review round: a verification's output is read between its fences (a multi-line command fooled the
  empty-output check), and a timeout counts as output, so two timeouts in a row stop the loop; `file.ext:line` needs a
  source-file extension and clock times need seconds (`example.com:443` and `3:25` are no longer normalised away).
- Fourth review round, the user's call (a false negative is harmless, a false positive cuts escalation): line numbers
  are no longer normalised at all (`line 5` → `line 9` is progress), and the vacuous-verification check is opt-in.
- Fifth review round: a history entry keeps the start and the tail of the feedback (where the summary is), without
  ``` lines (an unclosed fence swallowed the brief sections after it); the fingerprint normalises only safe noise
  (hex addresses of 6+ digits, timestamps with a date, durations after „in/took/la”), so `expected 0x10`, `limit 3 s`
  and compared clock times stay; `rulare.verificare_pe_gol` must be true or false.

## [0.2.34] - 2026-11-27

From a second architecture proposal the user brought (an incident-investigation agent): the control plane is
deterministic and a partial failure no longer stops the analysis. 0.2.33 belongs to the parallel branch
`verificare-automata`.

### Added
- `TRANZITII` and `Rulare.trece`: every node state change goes through one table (`asteapta` → `ruleaza`/`blocat`,
  `asteapta` → `esuat` on an exception, `ruleaza` → `aprobat`/`coordonare`/`esuat`, `coordonare` → `aprobat`/`esuat`,
  anything → `asteapta` for a restart or a
  Meta reschedule). A transition outside it is not applied and leaves `tranzitie_nepermisa` in the log; a node reaches
  `aprobat` only after `ruleaza`. A test keeps direct `status` writes out of `graf.py`.
- Node field `cvorum: k`: the node starts once at least k dependencies are approved and the others have ended (failed
  or blocked), with a `cvorum` event naming the missing ones; below k it is blocked. The analysis synthesis has
  `cvorum: 2`: one lens failing on its whole chain no longer stops the analysis.
- `verifica_analiza` on a synthesis next to the lens reports requires a `## Limitări` section naming every lens whose
  report is missing or invalid; `graf.py analiza` exits 0 when the synthesis passed with a quorum.

### Fixed
- Briefs no longer point to an `ANALIZA.md` that failed its check (a rejected synthesis stays on disk).
- Tests: fake builders that returned `write_text`'s character count made the node fail with `TypeError` instead of
  the intended path; the Meta-reschedule test now starts from `ruleaza`, as the dispatcher does.

### Fixed (independent review of PR #46)
- On `resume`, a node approved on a quorum whose dependencies are still not approved goes back to `asteapta` (with its
  approved descendants, `cvorum_refacut` in the log): a resumed analysis kept „Limitări” for a lens that had passed.
- An `ANALIZA.md` left out of the briefs leaves one `analiza_omisa` event with its problems; the check runs once per
  file version, not for every brief.
- „Limitări” must name the lens as a whole word („riscurile” does not name `risc`); `graf.py analiza` turns exit 2
  into 0 only when the missing nodes are lenses.
- Second review round: `deblocheaza` knows `cvorum` (a node blocked below its quorum is released once a rescheduled
  dependency brings the quorum back); the analysis check's cache key includes the lens reports.
- Third review round: a lens counts as named in its exact form or as a stem after „lentila”/„raportul” („lentila
  tehnică” passed for nobody after round 1, so a quorum synthesis written naturally was rejected); `asteapta` →
  `esuat` is allowed, so an exception in a node rescheduled by Meta fails it instead of restarting it forever.

## [0.2.32] - 2026-11-27

Asked by the user after a conversation about orchestration (idle agents, routing, auditability ahead of more autonomous
agents). 0.2.31 is reserved for the parallel branch `verificare-automata`, which also owns `graf.py audit`.

### Added
- Hash chain in `_graf/log/evenimente.jsonl`: every line carries `prev`, the SHA-256 of the line before it (the first
  line of a new log has 64 zeros; an old log without `prev` is continued from its last line). `salveaza` keeps the line
  count and the last hash in `stare.json` (`jurnal`), so a cut tail is caught too. `graf.py lant <graf.yaml>` checks the
  chain (exit 0 intact, 1 broken). Limit: whoever rewrites the log and recomputes every hash, `stare.json` included,
  passes, and lines logged after the last save are not anchored; full assurance needs the last hash to leave the
  machine. The Meta-Agent's brief gets the events without `prev`.
- A `tura` event after every agent turn (agent, type, seconds, outcome) and a „Ocupare” section in `retro.md`: minutes
  of work per agent and their share of the working window (per runner start, so a pause for approval is not counted as
  waiting), the critical path through `depinde_de` with the nodes' durations, and a verdict that tells waiting caused by
  dependencies from time lost inside the nodes (checks, waited-for critics, runner).

### Changed
- Chain routing by recent results: `penalizare` reads the last 10 attempts per agent and type (`recente` in
  `stare_agenti.json`: approved, failed check, rejected by a critic). Before, the counters never expired and an agent
  that improved stayed at the end of the chain for good. Without three attempts in the window, the old counters decide.

### Fixed (independent review of PR #43)
- Failed nodes (`esuate`) count in the `recente` window, as in the old counters: without them, an agent with 8 failed
  nodes and 3 approvals was no longer penalized.
- A node's duration on the critical path is measured per runner start: a 3-hour stop before `resume` made the verdict
  say „dependencies” for a 10-minute run.
- A line half-written at an abrupt stop no longer glues to the next one: the first `log` after it ends it with a newline;
  `graf.py lant` reports such a line at the tail (exit 1) and accepts it in the middle when the next line chains to it.
  The retro and the Meta brief read the log through the same reader (split on `\n` only, broken lines skipped), so
  U+2028 in an event or a broken line no longer stops the retro.
- Second review round: a node that fell with `eroare` closes on the critical path (as in `concurenta`); a log with no
  `prev` at all is reported as unverifiable (exit 1), not as an intact chain; an unreadable `stare.json` gives exit 1
  with a message instead of a traceback; events without `t`/`ev` are skipped and a clock going back gives 0, not a
  negative duration. Two runners on the same `_graf/` at once would fork the chain (each continues from its own copy
  of the last hash); `lant` then reports a modified line.

## [0.2.30] - 2026-11-27

Optimization and verification of the runner, the hook and the planner rules, from the `optimizare` branch (PR #35,
shipped first as 0.2.25 on that branch), together with the Windows fixes from `windows-audit`; both joined into
one branch after 0.2.29, at the user's request (fewer branches).

### Changed (asked by the user on 2026-11-27: "prefer everything on Claude if the rest just sit idle")
- Claude first in every routing chain (Sonnet builds, Opus plans and judges); external agents are only fallbacks, for
  an exhausted Claude quota or an escalation.
- The default team (`rulare.echipa` left out) is `claude-sonnet` and `claude`: no more idle external tabs.
- `politica.critic_alt_model: true` in `agenti.yaml`: a critic only has to be another agent than the builder, so Opus
  reviews Sonnet; the log records `critic_aceeasi_familie`. `false` restores the cross-family rule.

### Fixed
- The secret scanner and the handover note (`log/<nod>.preluare.N.md`) walk the run folder with `os.walk` and prune
  `.git`, `node_modules`, Python caches and `_graf` instead of `rglob("*")` over everything; declared outputs outside
  the folder (`../…`) or inside `_graf` are still listed in the handover note.
- A secret together with a modified protected file now logs both events (`secret_in_cod` and
  `fisiere_protejate_modificate`) and tells the builder about both; before, the protected files were dropped.
- The retro skips blank lines in `log/evenimente.jsonl` instead of failing on them.
- `stare_agenti.json` is merged under a file lock (`graf/stare_agenti.json.lock`): each run re-reads the file and
  applies only its own changes, so counters from simultaneous runs add up instead of overwriting each other.
- The `superboris` hook removes system blocks in linear time: `citeste()` on 5,000 unclosed tags went from 1.27 s
  to 0.015 s, on 20,000 from 19.7 s to 0.064 s (Python 3.15, same results as before).

### Changed
- The planner's learned rules are merged from 14 into 4 (`graf/templates/reguli_planner.md`), without dropping a
  requirement.
- The builder brief names the agents a question should go to (`CATRE:` codex, agy, qwen or vibe), not codex, grok and
  opencode; any agent key in `agenti.yaml` is still accepted.
- The default team (`rulare.echipa` left out) is codex, agy, qwen and vibe: no more idle grok and opencode tabs.
- grok and opencode are out of the routing chains (`graf/agenti.yaml`): they were slow (a critique took 14 min at
  grok against about a minute at codex, Gemini and vibe). They stay defined and can still be named with `agenti:`.

### Fixed (from `windows-audit`, 24.11, and the sixth review of PR #38)
- On Windows, a TUI agent herdr does not know (vibe) is seen as alive from the shell's child processes, not from the
  foreground process herdr reports (the shell itself): before, vibe was taken for an agent that had left its tab.
- The validate command given to a planner quotes paths with spaces in double quotes (single quotes are not quotes in
  cmd.exe) and, on Windows, starts with `& ` so PowerShell runs it; the runner's own interpreter starts the
  commands it runs itself. A run folder with spaces is still not supported: `{{GATA}}` and `{{INTREBARE}}` in
  the templates are not quoted yet (`test_o_rulare_intr_un_folder_cu_spatii_se_incheie` stays xfail).
- Node checks reach Git Bash through the environment (`eval "$GRAF_VERIFICARE"`), not through the Windows command
  line, which MSYS re-parsed (`\` became `\`, a multi-line command stopped at its first line); `PYTHONUTF8=1`
  unless the user set it.
- `lacat_fisier` also retries on `PermissionError`, and an unreadable lock file still reaches the timeout and the
  sleep (before, a lock that could not be created spun forever at 100% CPU)
- In the shared `stare_agenti.json`, the longest quota deadline wins: a run that guessed 5 hours no longer erases another
  run's real reset time (a lock file being deleted on Windows); a Meta proposal that could
  not be written because the lock stayed busy is logged as `propunere_neinscrisa` and listed apart in the retro, not
  counted as proposed.


## [0.2.29] - 2026-11-27

Asked by the user after comparing superboris with the conditions of an orchestrator that learns. 0.2.27 and 0.2.28
are reserved for the parallel branches `noduri-izolate` and `banca-evaluare`.

### Changed
- The Meta-Agent no longer changes base rules on its own: `max_reguli_meta` defaults to 0, so every rule it proposes
  waits in `_graf/reguli_propuse.md`; `graf.py reguli_propuse <graf.yaml> [--accepta N] [--respinge M]` lists them and
  applies the user's decision one by one (decisions logged in `reguli_propuse.jsonl`).

### Added
- `graf.py nota <graf.yaml> <1-5> ["<sentence>"]`: the user's rating of a run, kept in `stare.json` and, per superboris
  version, in `graf/note_rulari.jsonl` (not committed); the retro ends by asking for it.

### Fixed (review of the unified PR #38)
- Isolation is opt-in (`rulare.izolare` defaults to `niciuna`) and marked experimental: the agent's tab starts in the
  run folder while the guards (secret scan, `protejat`, writes outside `iesiri`) look only at the copy, and `resume`
  rebuilds copies from scratch; to be redone. With `auto`, it is also prudent: a parallel node stays in the run folder, logged as `izolare_sarita` with the reason, when the
  folder has `.git`, `node_modules`, `.venv` or `venv`, when its check or brief uses the run folder's absolute path,
  when `_graf` is the run folder itself, or when the folder is over 200 MB. Before, `izolare: auto` broke graphs that
  passed on main (absolute paths failed every iteration; git in the copy worked on the real repo; dependencies were
  missing). Symlinks stay symlinks in the copy; a partial copy left by a failed rename no longer stops the node.
- `graf.py reguli_propuse` checks every role before writing anything, and it and the runner write `reguli_propuse.md`
  under a file lock (between processes); a multi-line Meta rule is kept on one line.
- `graf.py nota` writes `_graf/nota.json` instead of `stare.json`, which the runner rewrites from memory.
- `bench compara`: one extra iteration is agent noise; a regression is more than one and over 25%.
- The Meta rule proposal takes the file lock outside the run lock and survives a busy lock (`propunere_neinscrisa`);
  the planner rule, the chain warning and SKILL.md no longer say isolation is the default.

### Fixed
- A node approved and then stopped during the Meta step is no longer re-run on `resume` (seen live in
  `patrulater_html`: the approved test node was rebuilt from scratch); the approval is on disk before the Meta step.

## [0.2.28] - 2026-11-27

An evaluation bench, asked by the user: without one, a rule or a code change that makes results worse goes unseen.

### Added
- Three reference tasks in `graf/bench/` (`calc_py`, `patrulater_html`, `nota_md`): a small graph each, no plan review,
  `meta: la_probleme`, no approval and no final critic, plus an acceptance gate (`accept.py`) independent of the node's
  own verification. `calc_py` runs hidden tests; `patrulater_html` checks the HTML with the standard library and, when
  Playwright has Chromium, the displayed area on load and after dragging a vertex; `nota_md` checks headings, their
  order and the options table.
- `graf.py bench run [--sarcina X] [--dir D]`: a fresh run folder per task (default
  `~/Downloads/_bench/v<version>/<task>-<time>/`), the runner in the same process as `graf.py run`, then the gate; one
  JSON line per run in `graf/bench/istoric.jsonl` (run state, not committed) with the version, acceptance, runner exit
  code, minutes, iterations per node, handoffs, agents and Meta interventions, read by name from `_graf/`.
- `graf.py bench compara [--fata-de VERSION]`: the newest version in the history against the previous one (semver
  order) or the given one; `--istoric F` reads another history (the installed copy's, when releasing from a
  worktree). A regression is a task that passed and now fails, a median time per task over +50%, or more
  iterations in total; exit 1 on regression, 0 otherwise, 2 without data.
- `/livrare` runs `bench compara` before tagging when the history has the current version; a regression stops the
  release until the user explains it. `bench run` stays optional: it uses real quota.

## [0.2.27] - 2026-11-27

### Added
- Isolated parallel nodes (`rulare.izolare`, default `auto`): a node that can run at the same time as another
  unfinished node works in its own copy of the run folder (`_graf/wt/<node>/`, without `_graf`, `.git`,
  `node_modules`, `.venv` and caches). The builder, critics, questions, the `protejat` snapshot, the secret scan and
  the gate (also `graf.py verifica`) all use the copy. After approval only the files in `iesiri` (new, changed or
  deleted) come back to the run folder, before downstream nodes start; anything else stays in the copy and is reported
  to the critics. A failed node keeps its copy for inspection (named in `retro.md`); `run`/`resume` remove old copies.
  A chain graph makes no copy; `integrare`, read-all nodes, nodes without `iesiri`, analysts and planners stay in the
  run folder. `izolare: niciuna` keeps the previous behaviour.
- With isolation, tabs still start in the run folder: team tabs serve many nodes, and the codex/agy trust entry and
  the sandbox write zone belong to that folder, which contains both the copy and `_graf`.

### Changed
- The planner text pushes for width: with isolation, nodes with disjoint `iesiri` run in parallel safely and a chain
  is justified only by a consumed file (or a shared resource). The "chain graph" warning says so too.

## [0.2.26] - 2026-11-27

Found in the live test run `patrulater_html` (Windows, real agents), plus two ideas from recent papers.

### Fixed
- A team tab whose agent ran out of quota or left it is closed right after the handoff (asked by the user), instead
  of staying open and idle until the end of the run.
- herdr's `agent_not_running` (grok leaving its tab on Windows) is a handoff, not an error that sank the plan critic.
- codex's absolute reset time on a wrapped screen line ("try again at Nov 29th, 2026 11:34 AM") is read; before, the
  agent was skipped for the default 5 hours only.
- Plan critics: when an external critic fails, Claude takes over too (asked by the user), logged as
  `preluare_claude` with `familie_comuna: true` because the plan is Claude's own.
- The hook asks for the `herdr` skill deterministically (only with `HERDR_ENV=1`) and "before any herdr command".
- Review of PR #38: the team tab of an agent that is no longer running is closed too (before, it left the registry
  but stayed open, orphaned); an invalid or past absolute reset date no longer raises or unblocks the agent.
- The fake herdr in the tests recognises the Windows panel preparation (`$env:INVATARE_OPRIT='1'`): 19 tests that
  failed only on Windows now pass.

### Added
- A dose limit for rules the Meta-Agent writes from its own runs (`max_reguli_meta`, default 2 per run); the rest wait
  in `_graf/reguli_propuse.md` and the retro lists both (recursive degradation on synthetic data, Knowledge-Based
  Systems 354, 2026).
- A per-critic checklist (`_graf/liste/<node>.critic<k>.md`): requirements decomposed into yes/no questions with
  evidence, written at the first iteration, reused afterwards, editable by the user (Rec-CoT-Eval, Computer Speech &
  Language 100, 2026).
- Planner rule from the test run: phone and touch requirements are exercised directly by the gate (meta viewport,
  `touch-action`, a CDP touch drag).

## [0.2.25] - 2026-11-27

### Added
- superboris loads the official `herdr` skill together with `graf`: the magic-word hook asks for it and
  `superboris/SKILL.md` says so, so every herdr command in a run follows the official rules (`HERDR_ENV=1`, IDs read
  from JSON, `--no-focus`, only tabs the run opened are closed).
- Two planner rules learned on 2026-11-25 (`oferte_ai_chimica`), until now only in the installed copy: gates for
  documents (whole texts against the PDF body, tables cell by cell, mutant self-test in the integration gate) and
  approval/decisions (`aprobare: true` stops only after a plan review; user decisions numbered in `decizii.md`).

## [0.2.24] - 2026-11-26

0.2.23 is reserved for the open PR from the `optimizare` branch.

### Added
- Weak learning markers for dissatisfaction with pace ("nu e ok", "prea încet/lent", "mai repede"), measured on
  1,024 real short user messages: 8 of 9 matches asked for a different pace or agent allocation; the ninth quoted an
  answer ("ai zis că nu e ok"), so quotes (zis/spus/zici/zic că) are excluded; inflected forms ("prea lentă") count.
  Weak means queued for the next prompt, without an extra retro turn.
- Delivery procedure (`.claude/commands/livrare.md`, step 1): times written in the journal and in the PR report are
  checked against `git log` before committing (lesson L57, raised to level 2 with the user's approval).

## [0.2.22] - 2026-11-26

Recursive learning for Claude Code sessions and for superboris runs, as a third skill (`invatare/`, standard
library only, macOS and Windows). 0.2.21 is PR #33.

### Added
- A lesson registry (`~/.claude/invatare/registru.jsonl`, append-only events under a portable lock) with four
  destinations: `~/CLAUDE.md` `#lessons`, the auto-memory directory (feedback memories + index), superboris learned
  rules, and the learning procedure itself (`invatare/SKILL.md`, "Lecții despre învățare").
- An escalation ladder: a lesson broken a second time goes from text to a mandatory procedure step, then to a hook
  or test; steps 2 and 3 only with the user's approval. A level-3 lesson broken again needs a repair.
- Measurement: sessions (exposure), retro outcomes per marker (precision) and the effect of each escalation; when a
  marker is mostly wrong or an escalation does not help, `stare` proposes a lesson about the learning procedure.
- A `Stop` hook that finds the user's corrections (markers chosen from real transcripts), own mistakes and refused
  actions, and asks for a short retro in the same session; weaker signals queue and are handed over at the next
  prompt (`UserPromptSubmit` hook). A `SessionStart` hook records exposure and reminds what needs escalating, at
  most once a day. Graf worker sessions are excluded (`INVATARE_OPRIT=1`, set by graf.py when it starts agents).
- `importa` links the existing lessons (`#lessons`, feedback memories, learned rules) to the registry without
  touching the files.

### Security
- `~/CLAUDE.md` only takes lessons from a correction the `Stop` hook saw in a message the user typed in the
  current session (`--sesiune`, checked against `CLAUDE_CODE_SESSION_ID`), within 6 hours, and each correction
  authorizes a single lesson (the `adauga` event records which one). Text from tools or web pages cannot get there
  by being declared a correction. An explicit request in chat ("pune-o în CLAUDE.md") counts as such a message.
  The lesson's wording is not tied to the correction's, so a model misled during the retro could still spend that
  one authorization; the correction's quote stays next to the lesson in the registry. It is a procedural barrier,
  not a security boundary: a model with shell access can write the hook's session state itself.
- `reguli_securitate.md` stays hand-written: the registry refuses `superboris:securitate`.

### Changed
- The Meta-Agent no longer duplicates a learned rule: a rule that comes back (similarity >= 0.15 to a rule of the
  same role, the threshold of the rules report) is recorded as a broken lesson; matching and writing hold their own
  lock, so two Meta nodes with the same rule write it once.
- `graf.py reguli` uses the same similarity as the registry.

## [0.2.21] - 2026-11-26

### Changed
- When an agent does not work (silent, out of tokens, blocked, closed, or fails to start), Claude takes
  over at once instead of the next agent in the chain: the new `preluare` section of `agenti.yaml`
  lists who, per task type (Sonnet then Opus; Opus first for `judecata`, `planner` and `analiza`;
  `claude-opus-xhigh` then Opus for the Meta-Agent). A Claude stopped as slow takes over no critic. It also takes
  over nodes with `doar: true` (event `preluare_in_afara_listei`), which used to fail. A critic stays
  from another family than the builder: when the builder is Claude, or both Claudes are out, the chain
  takes over as before. A slow critic (`rapid`) and rejected work (escalation) keep their own chains.
  Without a `preluare` section nothing changes. Event `preluare_claude`.

## [0.2.20] - 2026-11-26

The three items left open after 0.2.17. (0.2.19 is PR #29.)

### Fixed
- `protejat: [folder/]` no longer holds every protected file in memory: the snapshot is copied to
  `_graf/instantanee/<node>/` and compared file by file, then removed when the node ends. Peak memory
  for an 8 MB protected folder went from the folder's size to under 1 MB.
  No `protejat` entry takes the runner's own `_graf` folder any more (a `**/*` glob used to).
- A planner re-run after the Meta-Agent changed or removed one of its nodes no longer gets
  "duplicate id" feedback. The runner remembers the definition it applied from each fragment; the
  same definition is skipped and Meta's version stays. A different definition is still an error.

### Changed
- `graf.py`, the hook and `livrare.py` declare their Python (>=3.10) and packages in a PEP 723
  header, so `uv run --script` runs them without relying on `python3` from PATH or its packages.
  The skills call the runner with `uv run --script`; `install.sh` registers the hook with uv when
  it is on PATH (and moves a hook it wrote earlier with `python3`), otherwise keeps `python3`.

## [0.2.19] - 2026-11-26

The method uses what herdr 0.9.5 offers beyond tabs and agents, with the official herdr skill as the reference.

### Added
- At start the runner reads `herdr integration status` and logs `integrari_herdr` (with the
  `herdr integration install …` command) for agents installed on the machine whose herdr state
  integration is outdated or missing. The runner relies on the `working`/`idle`/`blocked` state those
  integrations report. It does not install them: that rewrites the agent's own configuration.
- `herdr notification show` when the run stops for approval (sound `request`) and when it finishes,
  with every node approved or not (`done`). The analysis phase does not notify (Claude goes on with
  the plan by itself). A notification that fails or hangs (10 s limit) never stops the run; a run that
  crashes sends none. `herdr integration status` has the same 10 s limit.
- `install.sh` writes the official herdr skill with `herdr --skill` into `~/.agents/skills/herdr` and
  links it into `~/.claude/skills/herdr` when herdr is installed and no herdr skill exists yet.
- `graf/SKILL.md` and `superboris/SKILL.md`: load the herdr skill, check `HERDR_ENV`, `herdr status`
  and the integrations before any run.

## [0.2.18] - 2026-11-26

Documentation and repository hygiene only; apart from the version bump, no change to the runner,
the hook or the skills.

### Changed
- `docs/arhiva/JURNAL_paralelism.md` and `docs/arhiva/JURNAL_ramase.md` are marked as archives and their delivery
  steps are ticked; the README lists the `docs/JURNAL_*.md` journals under "Structură".
- CONTRIBUTING says that `main` protection is kept by the process (not available on GitHub Free)
  and how a release is made by hand while Actions cannot start; GitHub releases were added for
  `v0.2.12`–`v0.2.14`, and `v0.2.11` got its archive.
- CLAUDE.md says what to use when `python3` lacks pytest or PyYAML.
- README opens with a short English summary and says the `CI` and `Release` workflows are disabled
  while Actions billing is blocked (and how to turn them back on).
- The test count in `docs/ANALIZA.md` (v0.2.15) is dated.

## [0.2.17] - 2026-11-26

What was left open after 0.2.15. (0.2.16 was never released: the docs-only PR #28 shipped as 0.2.18.)

### Fixed
- The magic-word hook no longer activates on a message from another Claude session
  (`<cross-session-message from=…>`, which reaches the hook as a prompt of its own). A person who
  mentions the bare tag, or quotes it in backticks, and then types the word still activates it; the
  full form with `from=` written in plain prose cuts the rest of the message, as for `agent-message`.
- `restaureaza` no longer reverts a protected file written meanwhile by a parallel node that has
  already started, finished or failed. It used to protect only running neighbours, matched paths with
  `fnmatch` and missed folders, `./`, case, absolute paths and `[id]` routes. The current node was
  rejected four times for files it never touched. Ancestors' files stay protected.
- `protejat: [folder/]` now protects the whole folder; it used to protect nothing.
- `**/` means zero or more folders in the static gate too, so `src/**/*.py` and `src/a.py` written
  by two parallel nodes is now reported as the same file.
- A duplicate or missing node `id` is an error with its position (`valideaza`, `run`, `resume`); a
  duplicate used to drop a node silently.

### Added
- A planner's fragment (`_graf/graf_nou/<nid>.yaml`) is checked before the critics and again at
  approval: structure, broken YAML, wrong types and write conflicts become feedback for the planner,
  not an exception in the node's thread. `fragment()` is idempotent when Meta reruns a planner.
- Files a node modified outside every node's `iesiri` are logged (`scriere_in_afara_iesirilor`) and
  shown to the critics. They are not rejected automatically, because the modification time cannot
  tell which of two parallel nodes wrote a file. This replaces the git-worktree idea, which most run
  folders (not git repositories) could not use.
- A folder written with a trailing `/` (`release-1.2/`, `.github/`) is a folder in the overlap rule
  even when its name has a dot.

### Changed
- Planner, SKILL and Meta texts: an edge is also justified when both nodes list the same file in
  `iesiri` (the node "scrie același fișier, în serie"), with the same wording as the gate's message.

## [0.2.15] - 2026-11-26

Plans now run in parallel where the work splits. The runner already started every node whose
dependencies were approved, but in 9 real runs the average node concurrency was 1.00–1.51: in
5 of 6 plans with tests, a single `teste` node was the root of everything.

### Added
- Node fields `intrari` (files of other nodes that a node reads) and `resurse` (things only one
  node may use at a time: a GPU, a CAD licence, a port).
- `graf.py valideaza` also accepts a whole `graf.yaml` (without touching the folder it is in).
  It rejects (`INVALID`) an edge with no consumed file and no shared resource, a node with
  dependencies but no `intrari`, and any two nodes that can run at the same time but write the
  same file, have `protejat` over the other's `iesiri`, read a file the other writes, or share a
  resource. It warns about a
  chain graph, a node that can be split, and a width above `max_taburi`. Two path patterns
  overlap when some path matches both; paths compare the same way on macOS and Windows.
- `forma` and `pornire` events in the run log; the plan width at the top of `graf_propus.md`;
  the deterministic report in the plan critics' brief.
- `retro.md` reports the measured concurrency (per-attempt segments, restarts excluded).

### Changed
- Acceptance tests are written per module (`teste_<modul>` → `<modul>`, `protejat` holding only
  that module's tests); a single `teste` node remains for a single module.
- Meta-Agent decisions that create a new write conflict between parallel nodes are rejected;
  hazards that already existed in the graph, and nodes already approved, do not block them.
- Planner, SKILL and Meta texts and `graf_exemplu.yaml` follow the new form.

### Notes
- Not yet run on real Windows: Windows paths are simulated in the tests.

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

`v0.2.0` through `v0.2.10+8` were tagged on 2026-11-24 before this changelog existed and have no
GitHub release. What changed and why is recorded in [docs/ANALIZA.md](docs/ANALIZA.md) and in the
git history (`git tag -l`, `git log`).
