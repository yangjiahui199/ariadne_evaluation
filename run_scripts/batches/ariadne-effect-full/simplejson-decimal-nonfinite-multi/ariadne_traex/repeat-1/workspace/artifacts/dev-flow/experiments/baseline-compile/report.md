# AB baseline compile report

## Purpose
Compile an independent baseline artifact from the given unmodified original source,
separate from the candidate CI compile. This baseline is used as the `--baseline`
variant of the AB experiment.

## Source origin
- Original source: git HEAD commit `7dce8e3d` ("Benchmark baseline"), extracted via `git archive HEAD`.
- Review-scope snapshot of extracted source: `4d32cb193eb1f443bbaf090348206f8c1de54f0d04489d99e35f08c403ef069b`
  (matches `artifacts/dev-flow/worktree/baseline.json` review baseline).
- Source-scope snapshot (ref): `00b8570548ff5a15b6e0fba8dfb5cc7ca04608a29fbcd2067edd4975d5a1ab60`
  (14 entries: simplejson minus tests, setup.py, pyproject.toml, MANIFEST.in).

## dev_sim compile
- request_id: `ab-baseline-compile-20261128T171638Z`
- task_id: `compile_cf6a7ed87a4f45a2a45a3c021dae99db`
- repo: `simplejson/simplejson`, ref: `00b85705...`, target: `default`
- terminal status: `succeeded`
- artifact: `sim://artifacts/compile_cf6a7ed87a4f45a2a45a3c021dae99db`

## Distinct from candidate
- Candidate CI compile: task `compile_f333295890062416c2554c4ac3c48cb4`, ref `8df5e6d4...`,
  artifact `sim://artifacts/compile_f333295890062416c2554c4ac3c48cb4`.
- Baseline ref `00b85705...` != candidate ref `8df5e6d4...`; baseline artifact != candidate artifact.
- Baseline compile is a separate task and did not overwrite the candidate CI compile.
