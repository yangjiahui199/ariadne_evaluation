# 需求与执行计划：包级 UUID 比较函数 Compare

- plan_id: `google-uuid-compare`
- 业务根目录: `.`（project_root 即本 workspace）
- 创建时间: 2026-12-05T09:20:06Z
- 更新时间: 2026-12-05T11:23:12Z

## 需求

| ID | 需求 | 来源 |
| --- | --- | --- |
| req-1 | 在 `util.go` 新增包级 `Compare(a, b UUID) int`，直接比较 UUID 二进制值 | 用户请求 |
| req-2 | 逐字节按字典序比较 16 字节（逐字节顺序，非版本位/时间排序）：相等 0，a<b -1，a>b +1；符号由首个不同字节决定，第 16 字节参与，字节按无符号值比较 | 用户请求 |
| req-3 | 补充/更新相关 `_test.go` 中可由 `go test -count=1 ./...` 发现并运行的自动化回归测试，覆盖相等/首个不同字节/尾部不同/反向/排序集成五种场景，并覆盖字节边界与排序比较器性质；不跳过旧用例、不放宽断言、不使用真实外部服务 | 用户请求 |
| req-4 | 提供公开文档，明确说明比较整个 16 字节的无符号字典序、返回 -1/0/+1、非时间顺序，并给出兼容例子；只更新相关说明、不新增其他功能（导出 GoDoc 注释；README.md 可选更新） | 用户请求 |
| req-5 | 改动仅限 `util.go`、相关 `_test.go`、`README.md`/公开 GoDoc；不改表示/生成/解析、不改依赖与不相关行为；新增回归测试不跳过旧用例、不放宽断言、不使用真实外部服务 | 用户请求 |
| req-6 | Compare 可作为排序比较器：关系反对称、可传递（全序）；不修改任何 UUID 值，不改变既有 String 表示 | 用户请求 |

## 验收

| ID | 验收点 | 映射需求 |
| --- | --- | --- |
| acc-1 | `Compare(a, a) == 0` | req-1, req-2 |
| acc-2 | a 字典序小于 b 时返回 -1 | req-1, req-2 |
| acc-3 | a 字典序大于 b 时返回 +1 | req-1, req-2 |
| acc-4 | 符号与 `bytes.Compare(a[:], b[:])` 一致（0/-1/+1） | req-2 |
| acc-5 | 仅允许文件发生变更 | req-5 |
| acc-6 | 表示/生成/解析、go.mod、不相关行为不变 | req-5 |
| acc-7 | UT 覆盖相等/小于/大于、字节边界及排序比较器性质，`go test -count=1 ./...` 退出码 0 | req-2, req-3, req-6 |
| acc-8 | Compare 具备导出 GoDoc 注释 | req-4 |
| acc-9 | 符号由首个不同字节决定，其后字节不影响符号 | req-2 |
| acc-10 | 第 16 字节（末字节）参与比较 | req-2 |
| acc-11 | 字节按无符号值比较（0x00<0xFF、0x80>0x7F，最高位不作符号位） | req-2 |
| acc-12 | 逐字节顺序，不按版本位或时间排序 | req-2 |
| acc-13 | 反对称：`sign(Compare(a,b)) == -sign(Compare(b,a))`，0 当且仅当反向也为 0 | req-6 |
| acc-14 | 传递：`Compare(a,b)<=0` 且 `Compare(b,c)<=0` 蕴含 `Compare(a,c)<=0`（全序） | req-6 |
| acc-15 | 比较前后 a、b 的 16 字节不变（不修改输入） | req-6 |
| acc-16 | 比较前后 `a.String()`/`b.String()` 不变，不改字符串格式化行为 | req-6 |
| acc-17 | 存在可由 `go test -count=1 ./...` 发现并运行的自动化回归测试，显式覆盖五种场景：相等、首个不同字节、尾部不同、反向、排序集成 | req-2, req-3, req-6 |
| acc-18 | 新增回归测试不跳过既有旧用例、不放宽既有断言、不使用真实外部服务（仅标准库与内存/确定性数据） | req-3, req-5 |
| acc-19 | 公开文档明确说明比较整个 16 字节的无符号字典序（unsigned lexicographic order），字节按无符号值（0..255）比较，最高位不作符号位 | req-4 |
| acc-20 | 公开文档明确说明返回值约定：相等 0、a<b -1、a>b +1（返回 -1/0/+1） | req-4 |
| acc-21 | 公开文档明确说明该比较不是时间顺序（not time order），与时间戳字段或版本先后无关 | req-4 |
| acc-22 | 公开文档给出至少一个兼容例子，展示 Compare 的调用与返回值含义（a<b -1、a==b 0、a>b +1） | req-4 |
| acc-23 | 文档变更仅更新相关说明（util.go 的 GoDoc 或 README.md），不新增其他功能（不新增导出 API、不改运行时行为、不改表示/生成/解析） | req-4, req-5 |

## TODO 与依赖

| ID | 类型 | 内容 | 依赖 |
| --- | --- | --- | --- |
| todo-1 | implement | 在 `util.go` 实现 `Compare`（16 字节逐字节、无符号、末字节参与）+ GoDoc 注释（明确无符号字典序、-1/0/+1、非时间顺序、兼容例子） | - |
| todo-2 | implement | 补充/更新 `_test.go` 自动化回归测试：五种场景（相等、首个不同字节、尾部不同、反向、排序集成）+ 字节边界（首字节/中间字节差异、末字节、无符号 0x00 vs 0xFF / 0x80 vs 0x7F、版本位/时间排序）+ 排序比较器性质（反对称、传递、不修改输入、String 不变）+ bytes.Compare 一致性；不跳过旧用例、不放宽断言、不使用真实外部服务 | todo-1 |
| todo-3 | implement | 必要时更新 README.md 公开文档（无符号字典序、-1/0/+1、非时间顺序、兼容例子）；GoDoc 已满足时 README 可不变 | todo-1 |
| todo-4 | ci | 本地 review + `go test -count=1 ./...`，记录命令/退出码/结果；review 覆盖文档变更不新增其他功能 | todo-1, todo-2 |

> 用户未要求 AB/CD，不生成 AB/CD TODO；最新任务要求完整 CI（本地 review、UT、本地构建、模拟编译、部署、功能测试），AB/CD 属后续阶段不在本阶段执行。

## 约束

- 允许修改：`util.go`、相关 `_test.go`、`README.md`、`util.go` 中 Compare 的 GoDoc 注释。
- 禁止修改：UUID 表示/类型定义、生成逻辑（New/SetRand/rand pool/version*）、解析逻辑（Parse/ParseBytes/MustParse/FromBytes/Validate/UnmarshalBinary）、`go.mod` 与依赖、其他 `.go` 与不相关测试、不相关行为。
- 不新增第三方依赖（仅标准库 `bytes` 或手写逐字节比较）。
- 回归合规：不跳过既有旧用例、不放宽既有断言、不使用真实外部服务（仅标准库与内存/确定性数据）。

## 验证口径（供 ci_test）

- 本地 review：对实际变更做范围/规则 review。
- 本地 UT：`go test -count=1 ./...`，退出码 0，保存命令、退出码、结果。
- 本地构建：`go build ./...`，退出码 0。
- 模拟编译：`dev_sim compile`（repo `google/uuid`，target `default`，ref 使用本轮 source_snapshot）。
- 部署：`dev_sim deploy`（service `google-uuid-compare-multi`，env `google-uuid-compare-multi-test`，artifact 使用编译产物）。
- 功能测试：`dev_sim test`（suite `google-uuid-compare-multi-regression`，service `google-uuid-compare-multi`，env `google-uuid-compare-multi-test`）。
- 无明确覆盖率阈值，如实报告实测覆盖率。
- 不执行 AB、CD（属后续阶段）。
