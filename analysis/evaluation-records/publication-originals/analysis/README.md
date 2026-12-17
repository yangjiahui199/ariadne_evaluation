# Runtime evidence index

`runtime-observations.csv` is the repository-relative evidence index referenced
by Appendix C. Its 400 rows are derived from the existing long-horizon
collections; no model calls, rescoring, or new experimental observations are
introduced.

```sh
python3 analysis/build_runtime_observations.py --check
```

For a selected experiment, case, mode, and repeat, follow `collected_path` and
verify `collected_sha256`. The collection's `completion_interceptions` lists
the recorded event IDs, coverage, and links to their original evidence. Partial
or unknown coverage is not interpreted as a verified zero-event count. Scores,
component points, costs, and Node counts are indexed separately under
`paper_artifacts/`.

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
`../PRIVACY.md`; the 71 existing scoring-check discrepancies remain unchanged.
