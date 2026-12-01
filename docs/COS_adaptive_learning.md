# Adaptive competency routing

The experimental controller learns which published competency to propose for a task. It runs above the graph runner. A selected competency expands into a normal graph with the user's task, the source version, the existing verification gates and the usual approval policy. An unknown task falls back to planning.

## Running the experiment

Choose a private SQLite file in an existing directory and set `SUPERBORIS_COS_DB` to its absolute path for runs that should contribute experience. With memory enabled, the runner records eligible completed single-competency executions. New graphs produced by `din_competente` pin the source competency digest. Unpinned historical graphs, multi-skill outcomes with ambiguous credit, tasks rejected by the existing data guard and successes without a complete execution audit do not supply training labels. The queue retains normalized task words, the skill version, outcome, an execution fingerprint, agent calls, agent seconds for this runner invocation and elapsed run seconds. Treat the DB and evaluation files as private operator data.

### Seed a new database

An empty queue needs two independently checked uses of the same competency version on distinct task descriptions. To collect them, choose two real requests that the published graph already satisfies without changing its node briefs or checks. For each request, use a separate directory and run `python3 graf/scripts/graf.py din_competente <directory> <skill>`. In its generated `_graf/graf.yaml`, set `rulare.sarcina` to the actual request and `rulare.critic_final: true`. Keep the generated node definitions, competency name and version pin. Run `graf.py run <graf.yaml>`, approve and resume as usual. The runner compares the effective graph against the published graph and requires a favorable task-bound final critic verdict plus complete audit. Inspect the deliverable for each request before treating the examples as labels. Check the queue count with `cos status` before learning. Requests requiring different work go through planning and cannot seed that competency directly.

Run the learner separately when the queue has accumulated examples. The following commands use the same local database. Replace CID with the candidate identifier printed by `learn`.

```sh
python3 graf/scripts/graf.py cos --db "$SUPERBORIS_COS_DB" status
python3 graf/scripts/graf.py cos --db "$SUPERBORIS_COS_DB" learn --budget 128
python3 graf/scripts/graf.py cos --db "$SUPERBORIS_COS_DB" validate CID heldout.json --actor Evaluator
python3 graf/scripts/graf.py cos --db "$SUPERBORIS_COS_DB" approve CID --actor Owner
python3 graf/scripts/graf.py cos --db "$SUPERBORIS_COS_DB" canary CID shadow.json --actor Evaluator
python3 graf/scripts/graf.py cos --db "$SUPERBORIS_COS_DB" plan "task description" --dir /path/to/new-project
python3 graf/scripts/graf.py cos --db "$SUPERBORIS_COS_DB" monitor CID monitoring.json --actor Evaluator
```

A successful plan command writes `_graf/graf.yaml` exclusively. A planner fallback returns `skill: null` and creates no graph. Run and validate a selected graph through the existing runner. The operator owns the database, supplies independently labeled suites, and controls access. Actor names provide attribution. They are not authenticated identities. Runner-launched agents cannot use the governance CLI to approve or validate.

To run the controller and existing executor together, use a fresh workspace:

```sh
python3 graf/scripts/graf.py cos --db "$SUPERBORIS_COS_DB" solve "task description" --dir /path/to/fresh-project --max-calls 12
```

A miss creates the existing planner graph. An exact task match reuses the pinned graph. For a different request, the planner receives the prior graph as a reference and creates task-specific briefs and acceptance checks. Adapted graphs do not receive direct competency execution credit. Both routes use the runner's call-budget enforcement, approval and normal exit status (including code 3 for approval). Resume through `graf.py resume <graf.yaml>`. Keep the database environment setting for the resumed process. A budget limits runner calls; the existing runner lets already-started work finish.

## Learning and compilation

The learner requires at least two distinct verified successful task descriptions for the same competency version. A bounded set of recent training demonstrations becomes a portable deterministic routing policy. The baseline uses the existing skill-name and description similarity policy. An active policy can improve matches with successful demonstrations. The nearest-example method also suppresses a skill on a normalized task previously associated with failure. Failure observations are evidence for reviewing a route and do not rewrite the competency itself.

The automatic selector uses historical held-out accuracy gain for accepted comparisons and penalizes rejected methods in the same catalog. It considers the positive-only and failure-aware policies. The optional `--method dspy-labeled` uses DSPy's actual `LabeledFewShot.compile` to select labeled demonstrations and exports them to the same offline evaluator. It needs DSPy only for learning; inference and validation use the standard runner environment. Version 3.5.0 was exercised with no model or network calls during optimization. This experiment provides deterministic route compilation. It does not generate arbitrary executable code or optimize a frontier model's prompts.

## Independent benchmark and governance

Each suite is a JSON array with 4–1,000 objects. Every object supplies `task`, `expected` (a registered skill name or JSON null for abstention), and `kind`. Include all four categories: mandatory, security, regression, generalization. Security cases require abstention; generalization cases require a skill. Keep families of paraphrases in one partition when preparing the suites. The controller rejects overlap by normalized word set. This catches reorderings and exact repeats, but cannot detect semantic paraphrases independently.

The evaluator runs the incumbent and candidate on the same inputs and records counts, classification errors and measured routing nanoseconds. Both policies use zero inference calls at routing time. This first experiment uses accuracy as utility, requires every hard case to pass, and requires strict accuracy improvement on held-out data. The separate shadow canary must pass every case before the active pointer changes. A failing monitoring window atomically restores the parent. SQLite transactions bind the program digest, baseline, reviewer, approval and evaluation evidence. A changed catalog invalidates the learned route and returns routing to the static policy.

This is an opt-in operator-driven experiment. Monitoring is triggered by an explicit new suite. Production scheduling, authenticated operators, live model-backed optimizers (BootstrapFewShot, MIPROv2, GEPA, SIMBA, and Ensemble), semantic split auditing and latency or cost calibration require further evaluation. The source proposal's projected success and cost curves are research hypotheses.
