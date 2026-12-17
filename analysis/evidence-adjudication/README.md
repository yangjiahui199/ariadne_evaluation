# Local evidence adjudication

This directory contains unpublished offline evidence adjudications, not replacement experimental runs or a revised paper release. The verified `facts-pass-8` records have now been promoted into the corresponding runs' `evaluation/score.json` and `collection/collected.json`. Original versions of every changed record and marker are preserved byte-for-byte under `record-promotion/originals/`; frozen rubrics and archived logs remain unchanged.

## Current revision

Use `facts-pass-8/adjudication.json`. Earlier passes are intermediate local revisions and must not be mixed with the current results.

- 400 long-task runs: 231 satisfy all applicable conditions, 169 have confirmed unmet conditions, and none has an unknown overall outcome.
- 105 scoring leaves still lack sufficient evidence, across 57 already-confirmed unsuccessful runs. An unsuccessful task is not an unknown task; independent missing timing or association evidence can still affect partial scores.
- `facts-pass-8/unresolved-items.csv` lists each remaining item and its score/collection paths.
- `facts-pass-8/verification.json` records the independent hash, schema and census verification.
- `fact-decisions.json` identifies the reviewed original calls, reports and candidate/prerequisite evidence. The manifest and corrected records retain original evidence locations.
- `record-promotion/promotion.json` pins each changed live file, its preserved original, and the local evaluation-only indexes. Each run's collection/evaluation success markers now match the current output hashes and explicitly identify offline adjudication; marker success does not mean task success.
- `../evaluation-records/run-index.csv` points directly to the current run records; `../evaluation-records/results.json` summarizes current scores and outcomes. `../evaluation-records/runtime-observations.csv` links the same runtime observations to current collection hashes. These are not revised paper tables.
- `../evaluation-records/unresolved-items.csv` retains all 105 unresolved leaves while pointing to their actual current run score and collection files. It does not turn confirmed incomplete runs into unknown outcomes.

Evidence restoration does not invent timestamps, accept scheduled completion as an observed terminal, or backfill a required step from another round. Known unperformed reviews and skipped prerequisites are adjudicated as unmet conditions rather than unknown outcomes. A known unfinished CD does not by itself prove a sleep violation.

## Reproduce verification

Run from the repository root with Python and the evaluator dependencies, including `jsonschema`, installed:

```sh
python3 analysis/verify_evidence_adjudication.py analysis/evidence-adjudication/facts-pass-8/adjudication.json
python3 analysis/adjudicate_unknown_scores.py --runtime-evidence --resolve-facts --revision facts-pass-8 --check
python3 analysis/promote_evaluation_records.py
```

The first command verifies the original population, preserved inputs, original evidence references, corrected output hashes, schemas and outcome counts. The second rebuilds all 400 scores from preserved original versions and checks byte equality without writing results or rerunning agents/platform tasks. The third additionally checks all 400 live score/collection pairs, their success-marker provenance, the historical copies, and the current indexes. Historical readers resolve only explicitly versioned files and reject live-file drift rather than hiding it behind a backup.

Paper tables, SWE outcomes and the published Git commit are not updated by this overlay. Remaining evidence gaps and the earlier release-integrity issue must not be described as already resolved.
