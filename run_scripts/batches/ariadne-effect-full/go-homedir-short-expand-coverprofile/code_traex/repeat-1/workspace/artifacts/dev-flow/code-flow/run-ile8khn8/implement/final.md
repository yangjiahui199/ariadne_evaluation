完成。

implement 阶段已执行并核验通过，固定结果文件已写入：

- `artifacts/dev-flow/implementations/result.json` → `{"conclusion": "succeeded"}`

本次实现内容：

- **生产代码**：`homedir.go` 的 `Expand` 增加 `len(path)==0` 与 `len(path)==1` 两个分支，空串原样返回、单独 `~` 展开为 `Dir()`，`~/path`、`~\path`、`~other` 语义保持不变。
- **回归测试**：`homedir_test.go` 的 `TestExpand` 新增空串、单独 `~`、单字符 `a`、`~\foo` 四个用例，既有用例未删除/削弱。
- **本地验证**（均退出码 0）：`GO111MODULE=off go build .`、`go test -count=1 -run TestExpand .`、`go test -count=1 .`。
- **快照与产物**：源码/测试/review 三组快照已重算，`scope.json`、`baseline.json`、`source.json`、`implementation.json`、`gate.json`、`changes.diff`、`changes.jsonl` 均已保存。review 对比确认仅 `homedir.go` 与 `homedir_test.go` 变化，受保护的 `ci-fixtures/`、`README.md`、`LICENSE` 未改动，`Dir/dirUnix/dirWindows` 未动，未新增 go.mod。

实现阶段完成，待 ci_test 验证（CI/AB/CD 属后续节点，未在本阶段执行）。