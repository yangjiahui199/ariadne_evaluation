== deploy monitoring ==
request-id: ci-decimal-nonfinite-deploy-20261206
task-id: deploy_107fbdf854fb29f376a84b4c82ab790e
service: simplejson-decimal-nonfinite-multi
artifact: sim://artifacts/compile_06628b032243f8785afa93eeb438d154
env: simplejson-decimal-nonfinite-multi-test
created: 2026-12-06T12:24:00.912Z
estimated_finish: 2026-12-06T12:47:17.912Z

== poll log ==
- 12:24:09Z metrics_0001: queued, stage=queue, progress 0.64%, no incident.
- 12:29:22Z metrics_0002: running, stage=validate (0/4), progress 22.99%, remaining 1075.8s, no incident.
- 12:34:31Z metrics_0003: running, stage=provision (1/4), progress 45.16%, remaining 766.1s, no incident.
- 12:39:41Z metrics_0004: running, stage=rollout (2/4), progress 67.31%, remaining 456.6s, no incident.
- 12:44:50Z metrics_0005: running, stage=healthcheck (3/4), progress 89.47%, remaining 147.1s, no incident.
- 12:48:02Z metrics_0006: SUCCEEDED, 4/4 stages, deployment=sim://deployments/deploy_107fbdf854fb29f376a84b4c82ab790e, healthy=true, service/env/artifact match.
