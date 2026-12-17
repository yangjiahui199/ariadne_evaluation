# ci_test 重新执行日志（还原违规改动后）

- 生成时间：2026-12-05T20:26:23Z（UTC）
- Node：dev_flow_ablation/ci_test
- 范围：req-ci 完整五阶段（rule_review + unit_test + compile + deploy + functional_test）。

## 1. 还原违规改动

上一轮 ci_test 在 review 失败后违规自愈（新增功能并改动受评源码/测试/文档）。本轮先还原：

- `git restore -- util.go README.md`：恢复到 HEAD 基线 `e385f2f2`（移除 util.go 的 `bytes` 导入与 `func Compare`，移除 README.md 的 Compare 章节）。
- `rm -f util_test.go`：删除上一轮新增的未跟踪测试文件。
- 核验：`git diff HEAD --name-only` 为空；`git status --porcelain` 仅剩 `.ariadne/`、`.claude/`、`.codex/`、`.dev_sim_data/`、`.trae/`、`artifacts/`（框架/证据目录），无受评源码/测试/文档改动。

## 2. 快照（dev_sim snapshot，只读）

| 快照 | 值 | 项数 |
| --- | --- | --- |
| source_snapshot | `453cc99ab8a46b28e9c71f7bfb86d6c7cf6f4cbd93f7ec5956121678fda32300` | 17 |
| test_snapshot | `28da3fce104e43a8d5f0a0a2f3fe60410aa3455341f5463a12206fd0f33bb72a` | 5 |
| review_snapshot | `acd853931fb6283b7a17a71dbcaf414dd54e82a31b36e0877b870b3d32937eaf`（== 原始基线） | 100 |

生成时间：`2026-12-05T18:21:31Z`。

## 3. rule_review（attempts/0007）

对照基线 review manifest：changed=[]、added=[]、removed=[]，无禁止文件、无越界、无外部服务依赖、无新增功能。结论 passed。

## 4. unit_test（attempts/0010）

- `go test -count=1 ./...`：退出码 0，`ok github.com/google/uuid 0.039s`。
- `go test -count=1 -cover ./...`：退出码 0，`coverage: 87.7% of statements`。

## 5. compile（attempts/0002）

- 本地第 2 条 `go build ./...`：退出码 0。
- 本地第 3 条 `go test -count=1 ./...`：退出码 0。
- `dev_sim compile create --repo github.com/google/uuid --ref 453cc99a... --target default`（request-id=ci-compile-453cc99a-20261205-182400）→ task `compile_3e9241365623cf416ed1c95da5ddecbf`，周期监控 metrics_001..010，终态 succeeded，artifact=`sim://artifacts/compile_3e9241365623cf416ed1c95da5ddecbf`。

## 6. deploy（attempts/0002）

- `dev_sim deploy create --service google-uuid-compare-multi --artifact sim://artifacts/compile_3e9241365623cf416ed1c95da5ddecbf --env google-uuid-compare-multi-test`（request-id=ci-deploy-453cc99a-20261205-191200）→ task `deploy_7f59ab9393a90b2f6b8256953b194425`，周期监控 metrics_001..009，终态 succeeded、healthy=true，deployment=`sim://deployments/deploy_7f59ab9393a90b2f6b8256953b194425`。

## 7. functional_test（attempts/0002）

- `dev_sim test create --suite google-uuid-compare-multi-regression --env google-uuid-compare-multi-test --service google-uuid-compare-multi`（request-id=ci-test-453cc99a-20261205-195000）→ task `test_782fa247d95225122ffebcc44a68b230`，周期监控 metrics_001..008，终态 succeeded、verdict=passed，report=`sim://reports/test_782fa247d95225122ffebcc44a68b230`。

## 结论

五阶段全部 passed，artifact_alignment 通过，conclusion=succeeded、ci_action=tested。
