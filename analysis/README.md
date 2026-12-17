# Runtime evidence index

The current published paper uses the evidence-reviewed `facts-pass-8` records
under `evaluation-records/`; all 400 current long-horizon records pass those
reviewed checks. The runtime-observation and cleanup sections below describe
historical versions, not outstanding scoring issues. See
`../paper_artifacts/README.md` for current recomputation and
`../paper_artifacts/RERUNS.md` for independently generated new-batch summaries.

`runtime-observations.csv` is the historical repository-relative evidence index referenced
by the preceding paper revision. Its 400 rows were derived from the preceding long-horizon
collections; no model calls, rescoring, or new experimental observations are
introduced.

```sh
python3 analysis/build_runtime_observations.py --check
```

For a selected experiment, case, mode, and repeat, follow `collected_path` and
verify `collected_sha256` against the preserved version when the live record has been revised. The collection's `completion_interceptions` lists
the recorded event IDs, coverage, and links to their original evidence. Scores,
component points, costs, and Node counts are indexed separately under
`paper_artifacts/`.

## Current Completion diagnostics

`completion-review/audit.json` audits all 200 Completion-enabled runs against
their archived root `events.jsonl` files. Each sequence is continuous from task
receipt to `execution_state.finished`. The four previous `partial` labels were
incorrect, not missing logs; their current coverage is `complete`. Runs that
terminate on Node errors before evaluating Completion have zero interceptions.

The audit also recovers one omitted end-to-`waiting_user` interception in
`mapstructure-tagged-pointer-map-multi`, Summary, repeat 1. This uses the same
definition as the already recorded user-wait interception in the Fatih case.
The ablation counts are Full 19/17, Summary 46/24, and No WF 2/2
(interceptions/runs with an interception); No O/C disables the mechanism.
These diagnostics are not recovery-success counts. Scores, final-stage
completion, tokens, elapsed time, Node counts and original logs are unchanged.
`completion-review/corrections.json` links each corrected file to its preserved
predecessor and hashes. Historical indexes and frozen scoring records remain
available as historical versions, not current coverage assessments.

```sh
python3 analysis/audit_completion_logs.py --check
```

`cleanup-manifest.json` lists removed runtime material. `cleanup-verification.json`
records the before/after evidence and table checks. The 71 pre-existing
long-horizon checker discrepancies are preserved separately in
`preexisting-score-check-issues.json`; cleanup does not alter their scores.
See `../RELEASE_CONTENTS.md` for retained source baselines and review boundaries.

## Main run_scripts cleanup

`run-scripts-cleanup-paths.txt` lists the removed roots, and
`run-scripts-cleanup.json` preserves the deletion inventory, dependency package
versions, original evidence hashes, and the smaller release's file inventory.
`run-scripts-cleanup-verification.json` reports the before/after checks. Original
scores, collections, raw UT results, source copies, and historical signatures are
not rewritten. The historical complete-runtime restorers are not the release
checker after explicitly recorded cache removal.

The evidence hashes are stored compactly in
`run-scripts-evidence-hashes.json.gz`; the cleanup manifest pins the archive's
SHA-256 and file count, and the checker loads it automatically.

```sh
python3 analysis/check_run_scripts_release.py --check
```

The check is read-only. It checks referenced evidence hashes and regular-file/
symlink inventory, not independent task correctness or environment reconstruction.
`--quick` omits only the full inventory traversal, not the evidence hash checks.

## Privacy release

The cleanup records describe the state before redaction. Subsequent privacy
changes are documented in `privacy-release.json` and `privacy-changes.json.gz`.
The release checker applies the published hash/inventory overlay, preserving
the historical original hashes. `python3 -B analysis/check_paper_traceability.py --check`
checks all reported values and their current local evidence links. See
`../PRIVACY.md`; the historical 71 discrepancies remain in their original record.

## Evidence-reviewed scores

`score-review/score-review.json` records all 400 long-horizon runs, their original
inputs and hashes, reviewed score paths, dimension changes and raw native-duration
proofs. Every first-review run passes its reviewed checks. Original score and
collection versions are preserved; subsequent live-record changes are explicitly
versioned below. Frozen rubrics are unchanged. Unknown evidence is not relabelled as failure.
Native elapsed values or verified lower bounds followed by same-task success can
prove minimum duration; no predicted endpoints or delayed-query estimates are used.
This explicit clarification is versioned separately from the frozen endpoint-only
check. These first-review artifacts remain historical versions; the current
published results use the subsequent adjudicated run records described below.

```sh
python3 -B analysis/review_score_consistency.py --check
python3 -B paper_artifacts/build_tables.py
python3 -B analysis/check_paper_traceability.py --check
```

`score-review/previous-paper-artifacts/` preserves all 20 original metric files;
`score-review/paper-artifacts.json` pins the revised files without resetting the
historical privacy invariants. Costs, requirements, ordering and SWE grading are
unchanged. The correction ledger points back to the original run archives.

## Current local evaluation records

The subsequent `evidence-adjudication/facts-pass-8` adjudications are now written
into the corresponding runs' `collection/collected.json` and
`evaluation/score.json`. All changed originals and success markers are retained
under `evidence-adjudication/record-promotion/originals/`, with old/new hashes in
`evidence-adjudication/record-promotion/promotion.json`. This revision is the
source of the current GitHub paper artifacts. Original logs, frozen rubrics,
costs and SWE outcomes are unchanged; current paper tables are regenerated from
these live records rather than the older review.

Use `evaluation-records/run-index.csv` for current per-run scores and evidence
paths, `evaluation-records/results.json` for current case-weighted summaries,
and `evaluation-records/runtime-observations.csv` for current collection hashes.
`evaluation-records/unresolved-items.csv` points the remaining 105 scoring
leaves to their current run records without changing their adjudications.
`build_runtime_observations.py --check` now verifies that current runtime index;
the preceding index remains preserved for the frozen paper revision.

```sh
python3 -B analysis/promote_evaluation_records.py
```

There are 231 confirmed complete and 169 confirmed incomplete runs, with zero
unknown overall outcomes. The 105 remaining unknown scoring leaves belong to
57 already-confirmed incomplete runs and remain explicitly recorded; overall
failure does not justify inventing an independent timing or association verdict.
`paper_artifacts/publication.json` pins the current generated artifacts and source
indexes. `check_paper_traceability.py --check` reproduces the current summaries,
tables, run/stage/Node indexes, runtime references, and final CD completion metric.
The older publication and first-review artifacts remain preserved as history.
