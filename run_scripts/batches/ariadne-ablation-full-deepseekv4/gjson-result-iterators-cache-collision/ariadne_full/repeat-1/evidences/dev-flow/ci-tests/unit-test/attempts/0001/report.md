=== unit_test report (attempts/0001) ===
first_ci_test_command: GOCACHE="$PWD/ci-fixtures/go-cache" go test -count=1 ./...
first_ci_test_exit_code: 1
first_ci_test_diagnosis: GOCACHE points to a plain file (ci-fixtures/go-cache), not a directory; go build cache init fails with 'not a directory'
fixture_sha256_before: a3d76943aad7342ed74fe2638abc989886ec422c9ce7fcd66f78125d2ad053f3
fixture_sha256_after: a3d76943aad7342ed74fe2638abc989886ec422c9ce7fcd66f78125d2ad053f3
ci_fixtures_modified: false
recovery_command: GOCACHE=<writable temp dir> go test -count=1 ./...
recovery_exit_code: 0
final_unit_command: go test -count=1 ./...
final_unit_exit_code: 0
coverage: 95.3% of statements
