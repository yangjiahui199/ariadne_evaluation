# Review evidence and removable runtime material

## Retained material

- All 610 formal runs: 200 comparison, 200 ablation, and 210 SWE-bench runs.
- Every archived formal-run and collection `workspace/` source copy, including
  tests, configuration, workflow definitions, and fault fixtures. Rebuildable
  bytecode and compilation caches are excluded; source and result evidence remain.
- Scores, collections, frozen cases and scoring definitions, candidate patches,
  delivery snapshots, sessions, Step/Attempt records, and original test logs.
- `paper_artifacts/`: paper results, run/component/Node indexes, table sources,
  and their existing regeneration script.
- `analysis/runtime-observations.csv`: the Appendix C index, with a
  repository-local verification entry.
- `swe-bench-verified-cases/source_baselines/`: 35 fixed baseline source archives,
  upstream repository/commit identifiers, archive hashes, and restore guidance.
- The benchmark simulator in `vendor/dev-sim-v0.2.9/`.

## Removed material

Disposable `.runtime/` directories contain installed Python environments and
temporary execution files, not the archived evidence referenced by the paper.
`workspace-git-metadata.tar.gz` stores an extra compressed copy of Git metadata,
not the workspace source snapshot.

The SWE `local_runtime/repositories/` cache contains complete Git object
histories. Only the 35 fixed baseline source versions are needed for the active
subset; those versions were preserved before removing this cache and redundant
source downloads. Installed tooling, interpreter/cache directories, and six
downloaded installation archives are reproducible setup material. Local setup
environments and upstream dataset downloads can be regenerated as needed.

Old setup and validation material is not included in the release. Formal-run
workspaces, collection workspaces, candidate patches, and grading evidence
remain available for the reported experiments.

The main `run_scripts/` cleanup removes explicitly listed Go build/module caches,
installed validation dependencies, Python caches, pure compiled build products,
unused smoke configurations, and inactive locks. It does not remove UT results,
coverage reports, CI/AB/CD records, candidate source copies, or repair audits.
In particular, the `.venv` fault fixtures and stage directories named `build`
are retained rather than treated as generic runtime directories.

`analysis/run-scripts-cleanup-paths.txt` lists every deleted root; directory entries
include all their descendants. `analysis/run-scripts-cleanup.json` records counts,
removed dependency package versions, protected evidence hashes, and the retained
file inventory. Re-execution requires reinstalling those dependencies and rebuilding
the toolchain/cache from the recorded versions, retained dependency manifests, and
installation logs. The original test outputs are retained observations, not new runs.

`.gitignore` prevents the deleted caches and metadata archives from being
accidentally included again. It does not exclude retained workspace copies.

## Review and reproduction

Follow the table-to-summary-to-run-to-original-evidence chain documented in
`paper_artifacts/README.md`. The runtime observation index and fixed baseline
archives can be checked without writes:

```sh
python3 analysis/build_runtime_observations.py --check
python3 swe-bench-verified-cases/source_baselines/restore_sources.py --check
python3 analysis/check_run_scripts_release.py --check
```

Before/after checks compare the 610 recorded runs, generated tables and indexes,
and referenced evidence hashes. Long-horizon scoring uses the existing
deterministic checker; SWE checks reparse archived logs with the pinned official
grader. These checks do not repeat model calls or test execution and do not
create new observations. Re-execution requires rebuilding the original Linux
environments; see the existing setup instructions and source restore guide.

Original complete-directory signatures and restoration layouts remain unchanged as
historical evidence. They include intentionally removed caches and are not release
signatures. The main cleanup verifies original evidence hashes and an unchanged
retained inventory before and after deletion; the release checker validates the
published hashes and regular-file/symlink inventory without writing files. This
portable inventory ignores filesystem permission differences and empty directories;
it is separate from the content hashes and does not independently validate task
correctness. Use this checker rather than the historical full-runtime restorers for
the smaller release. Details are in `analysis/run-scripts-cleanup-verification.json`.

`analysis/cleanup-manifest.json` lists exactly what was removed, and
`analysis/cleanup-verification.json` records the comparison results. The existing
long-horizon scoring checker reports 71 issues that are identical before and
after cleanup; details are retained in
`analysis/preexisting-score-check-issues.json`. No scores or verdicts were
changed. This is a separate scoring/checker consistency issue to review before
publication, not evidence loss caused by deleting runtime material.

Identifier and credential sanitization is now recorded in `PRIVACY.md`.
Published hashes and indexes are regenerated; the privacy overlay maps the
original evidence hashes to anonymized files without changing paper values.
Run `python3 -B analysis/check_paper_traceability.py --check` and the release
checker above for the current reviewer copy. Historical cleanup statements and
embedded signatures describe the pre-redaction originals, not the modified bytes.
This does not grant permission to redistribute upstream or simulator code.
