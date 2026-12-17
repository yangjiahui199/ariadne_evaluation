# CD Release Attempt 0001 — succeeded (verdict=released)

- node: dev_flow/cd_release
- request_id: cd-release-20261128T213835Z
- task_id: cd_88eee9f555716fd489e990fedd5f75b3
- service: simplejson-decimal-nonfinite-multi
- artifact: sim://artifacts/compile_f333295890062416c2554c4ac3c48cb4
- env: simplejson-decimal-nonfinite-multi-release
- strategy: canary
- source_snapshot: 8df5e6d46feecfd49939ee03637987803d3a10d603f8e918a33f47353309857d

## Result

- status: succeeded
- verdict: released
- release: sim://releases/cd_88eee9f555716fd489e990fedd5f75b3

## Stages

| stage | status |
| --- | --- |
| preflight | succeeded |
| canary | succeeded |
| promote | succeeded |
| observe | succeeded |

## Preconditions verified

- CI succeeded on the same candidate artifact (artifacts/dev-flow/ci-tests/ci.json, conclusion=succeeded, artifact=sim://artifacts/compile_f333295890062416c2554c4ac3c48cb4, source_snapshot=8df5e6d4).
- AB succeeded on the same candidate artifact (artifacts/dev-flow/experiments/ab.json, conclusion=succeeded, verdict=passed, task=ab_1b631dd28403681dca06684a9252b13f).
- Current source snapshot recomputed (source scope excluding build artifacts) equals CI source_snapshot 8df5e6d4 (14 entries).

## Raw evidence

- create: artifacts/dev-flow/releases/attempts/0001/create.json
- get: artifacts/dev-flow/releases/attempts/0001/get.json
- logs: artifacts/dev-flow/releases/attempts/0001/logs.json
- metrics: artifacts/dev-flow/releases/attempts/0001/metrics-0001.json .. metrics-0146.json
- wait trace: artifacts/dev-flow/releases/logs/cd-waits.jsonl
