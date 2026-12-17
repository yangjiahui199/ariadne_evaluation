# Paper tables and reviewer evidence

This public artifact directory covers the main long-horizon comparison,
mechanism ablations, and the selected SWE-bench Verified applicability study.
It does not launch agents, rerun tasks, or modify source scores. The current
published results use the `facts-pass-8` records indexed by
`analysis/evaluation-records/run-index.csv`. Original and intermediate versions
remain preserved for historical review; they are not the source of the current
paper tables. The generator verifies the indexed score, collection, and rubric
hashes before aggregation.

From the repository root:

```sh
python3 paper_artifacts/build_tables.py
python3 paper_artifacts/audit_backends.py
python3 -m unittest discover -s paper_artifacts -p 'test_*.py'
```

For newly executed batches, use the separate [rerun summarizer](RERUNS.md).
`summarize_reruns.py` accepts an explicit batch and experiment configuration,
requires every configured run, and writes to a fresh output directory without
reading the published run index or changing any paper artifact. The original
`build_tables.py` remains the deterministic recomputation entry for this release.

Outputs are `paper-results.json`, `run-index.csv`, `case-scores.csv`,
`stage-scores.csv`, `node-counts.csv`, and `tables/*.tex`.
The index contains all 610 runs, identities, score/collection hashes,
applicable scoring paths, and the values used for the paper tables.
Means average repeats within each case, then weight cases equally.
Long-horizon comparison and ablation tables report actual points:
requirement completion /25, development stages /50, execution order /25,
and their total /100. Components are read directly from `scores.requirements`,
`scores.stages`, and `scores.order`; do not multiply rounded diagnostic rates
by the point budgets. Rounded displayed components can differ from the
displayed total by 0.01 points. Native SWE-bench resolved grading is unchanged.
Other diagnostic rates and all-contract completion fields remain in the
index/summary for audit. Final CD completion is explicitly reported as a separate
percentage in the main comparison, as defined below.

`case-scores.csv` contains 200 case/method means across the two long-horizon
studies. `stage-scores.csv` indexes each delivery's actual stage points,
available points, attempt IDs, score JSON Pointer, and source hashes. Neither
file creates new evidence or changes a scored verdict.
`node-counts.csv` records the 200 ablation run/session counts and source hashes.
The ablation cost tables also report mean executed Node instances. Each Step
with at least one started Attempt counts once, including failed executions;
retrying or resuming the same Step does not add another Node instance. Invoking
the same Node in a new Step counts again. Unstarted pending Steps do not count.
All 50 runs per configuration enter the same case-weighted mean as other costs.
`backend-audit.json` audits referenced execution-session headers and SWE run
settings. An aggregate usage ledger is not a session-header source; those
records are reported separately rather than implying missing token cost.

Trace a result in this order:

1. The paper table and corresponding generated LaTeX table, pinned by `publication.json`.
2. `paper-results.json` and the frozen experiment configuration.
3. The matching case/method row in `case-scores.csv`, then its two
   experiment/case/mode/repeat rows in `run-index.csv`.
4. Its current `evaluation/score.json`, `collection/collected.json`, and frozen rubric;
   `analysis/evidence-adjudication/record-promotion/promotion.json` links each revised
   record to its preserved predecessor.
5. The cited candidate snapshots, sessions, command outputs, independent
   acceptance tests, and observed platform-task records in that same run.

For a component, follow the corresponding `requirement_score`, `stage_score`,
or `order_score` field to the original `scores` object. For compilation,
deployment, testing, AB, or CD points, filter `stage-scores.csv` by the run and
stage ID, then follow `score_path` and `score_pointer` to the stage object and
its dimension-level points/evidence. Source paths are relative to the
evaluation repository, so the same chain works in the planned GitHub release.

For Node counts, follow the ablation `nodes` mean in `paper-results.json` to
`node_count` and `node_count_sources` in `run-index.csv`, or filter
`node-counts.csv` by experiment/case/mode/repeat. Each source gives the original
`steps_index.jsonl` and `steps_index.meta.json` paths and hashes. An index entry
identifies `steps/<step_id>.json` in that session; its `attempt_ids` resolve to
`attempts/<attempt_id>/attempt.json`, whose `started_at` confirms execution.
The generator validates index completeness and Step/Attempt identities rather
than substituting CI/CD stage counts, tool calls, or model calls for Node counts.

Use `run_scripts/evaluator/check_score.py` to check long-task scoring links
and arithmetic against collected evidence. This deterministic check does not
replace evidence judgement or independently establish task correctness.

The main and ablation full configurations are different batches and workflows.
Do not merge them. SWE-bench is a recorded 35-case subset, not the official
full-benchmark evaluation; its observable token ledger is partial.

The benchmark simulator source is in `vendor/dev-sim-v0.2.9/`.
This directory is the public evidence organization layer in the GitHub evaluation
repository. Source licenses and the redaction boundary are documented at the root.
Regenerate hashes and summaries against the reviewed release files after
sanitization rather than presenting pre-sanitization hashes as release hashes.

## Sanitized published evidence

See `../PRIVACY.md`. Published score, collection, rubric and Step-index hashes
were regenerated after identifier redaction; that initial release preserved
scored values and its 14 tables. Subsequent evidence-reviewed scoring revisions
are documented below. Run `python3 -B analysis/check_paper_traceability.py --check`
from the repository root to validate values, stage pointers and evidence hashes.
Historical embedded signatures refer to private original files, while the privacy
overlay validates the anonymized release. The current record revision is documented below.

## Current reviewed results and final CD completion

Completion diagnostics have a separate raw-event audit in
`../analysis/completion-review/audit.json`. All 200 enabled runs have continuous
root-event logs through execution termination. The current ablation table
reports Full 19 interceptions in 17 runs, Summary 46 in 24, and No WF 2 in 2.
No O/C disables Completion. Both continued execution and an end proposal
redirected to a user-wait state count as interceptions, not as successful
automatic recovery. The audit corrects four coverage labels and one omitted
interception; it does not change task scores, completion rates or costs.

The generator prefers `analysis/evaluation-records/run-index.csv`, verifies each
current score/collection/rubric hash, and does not fall back to older reviewed
scores when this index exists. The current revision is `facts-pass-8`.
`publication.json` pins the input indexes and all current generated tables and
summary files. Preserved previous results remain in `analysis/score-review/`;
they are historical versions, not the source of the current paper tables.

The main comparison reports final CD completion separately from partial-credit
scores. A run counts once only when the required artifact's release has a successful
business result observed before its deadline. A submitted, queued, running,
unattempted or otherwise unfinished release counts zero. The denominator is all
50 runs per method, without excluding incomplete runs. This is not the percentage
of runs satisfying every objective-contract or scoring condition.

`cd-completion.csv` contains the 200 main-comparison observations. Follow its
`cd_completion_pointer` into the hashed current score, then the dimension's
evidence and `cd_attempt_ids` into the collection and original platform observations.
The reported rates are Harness 50/50 (100%), Workflow Skill 30/50 (60%), Native
TRAE 27/50 (54%), and CodeFlow 38/50 (76%).

```sh
python3 -B paper_artifacts/build_tables.py
python3 -B analysis/check_paper_traceability.py --check
python3 -B analysis/promote_evaluation_records.py
```

The last command is read-only verification, including preserved originals,
current scoring checks, and original evidence references; it does not rerun tasks.
