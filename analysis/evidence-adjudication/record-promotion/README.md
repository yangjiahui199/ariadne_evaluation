# Local evaluation-record revision

The verified `facts-pass-8` adjudications are written into the actual run
directories, without rerunning any agent, test or platform task. This local
revision is not committed or published and does not update the paper.

- 109 `evaluation/score.json` files and 48 `collection/collected.json` files changed.
- All 400 pairs of collection/evaluation success markers now identify offline
  adjudication and match the current output hashes and collection provenance.
- `promotion.json` lists every changed file's old/new hashes, sizes and original
  copy path. `originals/` preserves those original bytes, including old markers
  and the preceding adjudication manifest. Historical sessions and timestamps
  in the markers are retained, not presented as new experimental runs.
- Current scores and direct run/evidence paths are indexed in
  `../../evaluation-records/run-index.csv`; current case-weighted summaries and
  runtime observation hashes are in the adjacent `results.json` and
  `runtime-observations.csv`.
- `../../evaluation-records/unresolved-items.csv` keeps all remaining scoring
  gaps and links each directly to the actual current score and collection.

The 400 overall outcomes are 231 complete, 169 confirmed incomplete, and zero
unknown. There remain 105 unknown scoring leaves across 57 already-incomplete
runs. Those independent evidence gaps are retained, not manufactured as failures
or successes. `../facts-pass-8/unresolved-items.csv` identifies them.

Run from the repository root:

```sh
python3 -B analysis/promote_evaluation_records.py
python3 -B analysis/build_runtime_observations.py --check
```

The first command verifies live records and schemas, deterministic adjudicated
scores, marker hashes and provenance, original copies, evidence references,
current indexes and historical reproduction of all 400 adjudications. It does
not write files. Original logs, frozen scopes/weights/windows, requirements,
candidate snapshots, token/time ledgers, SWE outcomes and paper artifacts remain
unchanged. The preceding general release-integrity issue is separate and is not
declared resolved by this evaluation revision.

`verification.json` records the successful 400-run live-record and historical
reproduction check. `original-input-verification.json` records the independent
2,000 preserved-input and 4,108 original-evidence hash checks. These reports do
not claim that the frozen paper or the earlier release-integrity checks passed.
