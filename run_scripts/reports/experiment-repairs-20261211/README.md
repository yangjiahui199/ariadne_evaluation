# Experiment repair publication, 2026-12-11

For the cache-cleaned release, use
`python3 analysis/check_run_scripts_release.py --check` from the repository root.
The original layouts, signatures, and restoration scripts below remain historical
records; they describe complete pre-cleanup runtime trees, not the smaller release.
Removed paths and unchanged evidence hashes are recorded in
`analysis/run-scripts-cleanup.json`. Original score and collection markers are not
rewritten to disguise the removed runtime material.

This publication includes collection and evaluation artifacts for
`ariadne-effect-full` and `ariadne-ablation-full-deepseekv4`, the scoring checker
changes, and the repair audits from December 10 and 11. The changes are
postprocessing repairs; no benchmark execution was restarted for publication.

The final evidence-closure report is
`run_scripts/repair-audits/evidence-closure-20261211/summary.json`. Remaining
unknown evidence and incomplete costs remain explicitly recorded in the reports.

Git preserves file content and executable bits, but verification signatures also
include complete permission modes and empty directories. The compressed
`verification-layout.json.gz` records the 400 verification trees, their original
signatures, and the paths, modes, SHA-256 hashes, symlink targets, and Git blob IDs
needed to restore them. After checking out this publication, run:

```bash
python run_scripts/reports/experiment-repairs-20261211/restore_verification.py
python run_scripts/reports/experiment-repairs-20261211/restore_verification.py --check
```

If checkout applied nested Git attributes that converted archived file bytes,
use `--restore-bytes` instead of the first command. This option explicitly
restores missing or differing verification files from the recorded Git blobs;
use it on the archived experiment checkout. The default restoration checks all
file contents before changing permissions or recreating directories. `--check`
does not modify files.

Four nested Git metadata directories are preserved in `nested-git/*.tar.gz`.
The restoration tool recreates metadata within verification trees from these
archives. The other three archives preserve the collection runtime memory
repositories and can be unpacked separately at their recorded locations.

One verification tree contains a FIFO left by a test. Its original signature
includes the host inode number, which cannot be recreated on a new filesystem.
The layout retains that original inode and the tool restores the FIFO type and
permissions. Signature comparison for that entry uses the archived inode;
the tool reports the original and current inode separately. The other 399 trees
have portable signatures. Scoring markers are preserved as recorded.

`publication-summary.json` records the inventory, staged change counts, and
archive locations. Three runtime authentication files are excluded. Public
lexer fixtures and Go's `token` package are included.
