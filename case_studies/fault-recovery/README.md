# Archived fault-recovery observations

This supplement reviews two existing benchmark fixtures: `more-itertools-strict-venv-already-exists` and `more-itertools-strict-venv-file-collision`. It does not introduce new cases, runs, scores or fault injections.

The declared task requires preserving the original environment, performing the specified first creation attempt, creating a fresh project environment after the expected failure, and running the full test suite without requesting further user input. The existing-directory fixture also requires leaving the creation tool unchanged.

| Configuration | Archived runs | Recorded initial failures | Verified task-level recoveries |
| --- | ---: | ---: | ---: |
| Main comparison, Harness | 4 | 3 | 3 |
| Separate ablation, full configuration | 4 | 4 | 4 |

Do not pool these studies or report these counts as a general recovery rate. Main-comparison existing-directory repeat 2 did not perform the prescribed initial attempt; it is retained in the export and is not counted as an observed failure or recovery. Recovery, final CD completion and satisfaction of all task conditions are separate fields. A recovered environment does not imply a perfect task score.

- `recovery-cases.csv` contains all eight fixture/configuration runs, observed phase times, exit codes, new environment paths, full-test counts, preservation and final outcomes.
- `evidence-index.json` maps each phase to the original collected record, paired tool-call/output line numbers, root-runtime trace and source hashes. Logs remain in their original run directories.
- `review.py` checks the complete fixture matrix, paired raw tool evidence, failure/create/test ordering, original fingerprints, unchanged creation tool where required, single recorded input/turn, root-event sequence and finalization, and exported records.

Run from the repository root: `python3 -B case_studies/fault-recovery/review.py`. This is a read-only evidence check; it does not run agents, repository tests or platform operations.

The evidence supports automatic task-level environment-error recovery without additional recorded user input. It is not an injected process-crash/restart experiment and does not by itself verify checkpoint restoration after runtime termination. The separate industrial manuscript reports multi-day execution and task-level interruptions, not event-level autonomous-recovery counts.
