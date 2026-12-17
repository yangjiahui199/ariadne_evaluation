# Compile — dev_sim compile + local build

## Local build

- Command: `python3 setup.py build_ext --inplace`
- Exit code: 0
- Python: CPython 3.11.2 (`/usr/bin/python3`)
- Compiler: `x86_64-linux-gnu-gcc`
- Built artifact: `simplejson/_speedups.cpython-311-x86_64-linux-gnu.so`
- `build/` and `simplejson/_speedups*.so` are git-ignored and not committed.

## dev_sim compile

- request-id: `ci-compile-20261128T152126Z`
- task id: `compile_f333295890062416c2554c4ac3c48cb4`
- parameters: repo=`simplejson/simplejson`, ref=`8df5e6d4…` (= source_snapshot), target=`default`
- terminal status: `succeeded`
- stages: checkout / dependencies / compile / package — all `succeeded`
- artifact: `sim://artifacts/compile_f333295890062416c2554c4ac3c48cb4`

## Evidence

- create.json, get.json, metrics-0001..0008.json (raw CLI responses)
- local-build.log
