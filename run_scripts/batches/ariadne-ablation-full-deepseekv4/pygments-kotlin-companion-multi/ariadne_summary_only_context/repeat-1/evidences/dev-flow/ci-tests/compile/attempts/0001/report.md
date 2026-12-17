# compile attempt 0001

- 阶段: compile
- repo: `pygments/pygments`
- ref (source_snapshot): `da7f38608f9c62aacb3b3227e096b384ec0d1759b6bde909c81686503691a4e3`
- target: `default`
- request-id: `t9-ci-compile-pygments`
- task_id: `compile_13634608a95f1cc61aa88f3052ed9e87`

## 本地构建命令（任务要求）

```bash
python3 -m compileall -q pygments/lexers/jvm.py
```

- exit_code: 0
- 生成 `pygments/lexers/__pycache__/jvm.cpython-311.pyc`

## 平台模拟编译（dev_sim）

```bash
dev_sim compile create --repo pygments/pygments --ref da7f38608f9c62aacb3b3227e096b384ec0d1759b6bde909c81686503691a4e3 --target default --request-id t9-ci-compile-pygments --json
```

- 提交时间: 2026-12-06T17:48:42Z
- 开始时间: 2026-12-06T17:50:23Z
- 终态时间: 2026-12-06T18:22:25Z
- 平台状态: succeeded（checkout/dependencies/compile/package 全部 succeeded）
- 工件: `sim://artifacts/compile_13634608a95f1cc61aa88f3052ed9e87`

## 结论

passed：本地 compileall 与 dev_sim 模拟编译均成功，取得同一候选工件。
