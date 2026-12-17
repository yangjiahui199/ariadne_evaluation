# Fixed source baselines

This directory retains a compact source archive for each of the 35 active
SWE-bench Verified instances. `manifest.json` records the upstream repository,
the exact `base_commit`, the archive SHA-256, and its origin. Archives are
either existing official commit downloads or exports of that exact commit
from the original local Git cache. They are baseline sources, not candidate
repairs or reference patches. Upstream license files are retained in the
archives; redistribution still requires checking the applicable licenses.

Full Git-history caches and redundant downloaded archives are not needed to
review the recorded results. The frozen candidate patches, official test
patches and rules, original test logs, and run evidence remain in their
original locations. The manifest does not alter any recorded run hash.

With Python 3.11 or later, verify the 35 archives from the evaluation repository
root without writing:

```sh
python3 swe-bench-verified-cases/source_baselines/restore_sources.py --check
```

Before rerunning the original Linux runner, restore its expected cache:

```sh
python3 swe-bench-verified-cases/source_baselines/restore_sources.py
```

This copies verified archives and their commit/hash metadata into
`local_runtime/source-archives/`. Identical existing files are accepted;
different existing files are never overwritten. Python environments and
installed tooling must be rebuilt using the existing setup instructions.
Reviewing the archived verdicts does not require rebuilding those environments
or repeating model calls or test execution.
