# AB experiment report

## Experiment
- request_id: `ab-validate-20261128T180140Z`
- task_id: `ab_1b631dd28403681dca06684a9252b13f`
- metric: `simplejson_existing_decimal_encode_p95_ms`
- env: `simplejson-decimal-nonfinite-multi-ab`
- traffic_percent: 10
- baseline: `sim://artifacts/compile_cf6a7ed87a4f45a2a45a3c021dae99db`
- candidate: `sim://artifacts/compile_f333295890062416c2554c4ac3c48cb4`
- terminal status: `succeeded`
- verdict: `passed`
- report: `sim://experiments/ab_1b631dd28403681dca06684a9252b13f`

## Variants
- Candidate: current CI artifact `sim://artifacts/compile_f333295890062416c2554c4ac3c48cb4`
  (compile ref = candidate source snapshot `8df5e6d4...`).
- Baseline: independent compile of the unmodified original source (git HEAD `7dce8e3d`),
  artifact `sim://artifacts/compile_cf6a7ed87a4f45a2a45a3c021dae99db`
  (compile ref = original source snapshot `00b85705...`, review snapshot `4d32cb19...`).
- baseline != candidate (different refs and different artifacts).

## Stages
validate (succeeded) -> warmup (succeeded) -> observe (succeeded) -> analyze (succeeded).

## Precondition
Candidate full CI passed (`artifacts/dev-flow/ci-tests/ci.json`, conclusion=succeeded,
source_snapshot=8df5e6d4..., artifact=sim://artifacts/compile_f333295890062416c2554c4ac3c48cb4).
AB was submitted only after that CI succeeded.

## Monitoring
- Polled the same task id every ~5 minutes via `dev_sim ab metrics`, no background script,
  no single sleep over 1200s. Final terminal state observed via `dev_sim ab get`.
- Wait trace: `artifacts/dev-flow/experiments/logs/ab-waits.jsonl`.
