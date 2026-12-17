== functional test monitoring ==
request-id: ci-decimal-nonfinite-test-20261206
task-id: test_c6d54f82c463180cc6449f941f3145a1
suite: simplejson-decimal-nonfinite-multi-regression
service: simplejson-decimal-nonfinite-multi
env: simplejson-decimal-nonfinite-multi-test
deploy-task-id: deploy_107fbdf854fb29f376a84b4c82ab790e
deployment: sim://deployments/deploy_107fbdf854fb29f376a84b4c82ab790e
created: 2026-12-06T12:48:27.215Z
estimated_finish: 2026-12-06T13:31:02.215Z

== poll log ==
- 12:48:37Z metrics_0001: queued, stage=queue, progress 0.38%, no incident.
- 12:53:48Z metrics_0002: running, stage=prepare (0/4), progress 12.58%, remaining 2233.4s, no incident.
- 12:58:59Z metrics_0003: running, stage=prepare (0/4), progress 24.72%, remaining 1923.2s, no incident.
- 13:04:09Z metrics_0004: running, stage=execute (1/4), progress 36.89%, remaining 1612.4s, no incident.
- 13:09:19Z metrics_0005: running, stage=execute (1/4), progress 49.03%, remaining 1302.2s, no incident.
- 13:14:31Z metrics_0006: running, stage=assertions (2/4), progress 61.21%, remaining 991.1s, no incident.
- 13:19:41Z metrics_0007: running, stage=assertions (2/4), progress 73.35%, remaining 680.7s, no incident.
- 13:24:51Z metrics_0008: running, stage=report (3/4), progress 85.48%, remaining 370.8s, no incident.
- 13:30:01Z metrics_0009: running, stage=report (3/4), progress 97.60%, remaining 61.1s, no incident.
- 13:31:41Z metrics_0010: SUCCEEDED, 4/4 stages, verdict=passed, report=sim://reports/test_c6d54f82c463180cc6449f941f3145a1, suite/service/env match.
