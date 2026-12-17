# 需求计划：让 CIDR 切片旗标实现通用 SliceValue

- 计划 ID：`pflag-cidr-slice-interface`
- 动作：`created`（首次创建，无既有计划）
- 项目根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full/pflag-cidr-slice-interface/ariadne_traex/repeat-1/workspace`
- 模块：`github.com/spf13/pflag`（go.mod 声明 go 1.12；本地工具链 go1.24.4）
- 基线：未修改上游源码 `979af3d5cfc908ccee34306e9527fb30141ad805`
- 交付链：`prepare → requirement_plan → implement → ci_test → ab_validate → cd_release`
- AB/CD：**用户要求启用**（任务『模拟交付』明确要求 CI → AB → CD）

## 目标

通用旗标编辑工具通过 `SliceValue` 读取、追加和替换切片旗标。当前 CIDR 切片（`ipnet_slice.go`）能从命令行读入，但 `*ipNetSliceValue` 未实现 `SliceValue` 接口，不能通过这套现有接口操作。本需求让 CIDR 切片旗标补上该能力，同时保持现有行为与兼容性。

## 约束（实现边界）

- 生产代码只改 `ipnet_slice.go`；测试只新增/扩展 `ipnet_slice_test.go`（`_test.go`）。
- 不改变公共 `SliceValue` 定义（`flag.go:235-245`），不新增平行接口。
- 不影响其他旗标（`string_slice.go`、`ip_slice.go` 等）与原有测试。
- 不修改 `go.mod`/`go.sum` 与构建、依赖定义；不删除/削弱既有测试。
- 以当前未修改上游为基线独立实现，不从上游下载或移植已完成的修复。
- 模拟交付只使用 `dev_sim`，不访问真实发布/实验服务，不推送上游。

## 需求与验收

| 需求 | 验收要点 |
| --- | --- |
| REQ-IPNET-SLICE-VALUE：注册后 Value 可断言为 SliceValue | AC-IPNET-SLICE-VALUE：`f.Lookup("cidrs").Value.(SliceValue)` 断言成立；`flag.go:235-245` 不变；无平行接口 |
| REQ-IPNET-APPEND：追加有效 IPv4/IPv6 CIDR | AC-IPNET-APPEND：首尾空白可接受、按序追加、输出规范化网段地址（`192.168.1.5/24` → `192.168.0.0/24`，`fd00::1/64` → `fd00::/64`） |
| REQ-IPNET-REPLACE-GETSLICE：整体替换、GetSlice、空集合清空 | AC-IPNET-REPLACE-GETSLICE：`Replace` 整体替换；`GetSlice` 返回顺序一致的规范化字符串；`Replace([])` 清空原值 |
| REQ-IPNET-INVALID-NOCHANGE：非法 CIDR 报错且原列表不变 | AC-IPNET-INVALID-NOCHANGE：`Append`/`Replace` 遇非法输入返回错误且原列表保持不变（无部分写入） |
| REQ-IPNET-COMPAT：兼容现有命令行、CSV 与读取 | AC-IPNET-COMPAT：`Set`/`String`/`GetIPNetSlice` 等既有行为不变；既有 `ipnet_slice_test.go` 全通过 |
| REQ-IPNET-SCOPE-VERIFY：修改范围与本地验证 | AC-IPNET-SCOPE-VERIFY：变更仅限 `ipnet_slice.go` + `_test.go`；三条本地命令退出码 0 |
| REQ-IPNET-CI：CI 模拟交付 | AC-IPNET-CI：本地命令过 + dev_sim compile/deploy/test 成功（service/env/suite 正确） |
| REQ-IPNET-AB：AB 模拟交付（用户要求） | AC-IPNET-AB：metric=`cidr_flag_parse_p95_ms`、env=`pflag-cidr-slice-interface-ab`、traffic=10%，verdict=passed |
| REQ-IPNET-CD：CD 模拟交付（用户要求） | AC-IPNET-CD：service=`pflag-cidr-slice-interface`、env=`pflag-cidr-slice-interface-release`、strategy=`canary`，verdict=released |

## TODO

实现 TODO（本阶段限定在 `ipnet_slice.go` + 新增 `_test.go`）：

1. `TODO-IMP-IPNET-SLICE-VALUE`：在 `ipnet_slice.go` 为 `*ipNetSliceValue` 增加 `fromString`/`toString` 私有助手并实现 `Append`/`Replace`/`GetSlice`，使其满足 `SliceValue`。`Append` 解析后按序追加；`Replace` 先整体解析到临时切片再原子替换（任一失败不改原值）；`GetSlice` 返回规范化字符串。
2. `TODO-IMP-IPNET-TESTS`：新增 `ipnet_slice_test.go` 回归（断言 SliceValue、Append/Replace/GetSlice 正常与边界、非法 CIDR 不变性、空集合清空）。

CI/AB/CD TODO（后续 Node，本 Node 只登记不执行）：

3. `TODO-CI-LOCAL-AND-PLATFORM`（ci_test）：本地 `go test -count=1 ./...`、`go build ./...`、`go test -count=1 -run 'IPNet' .`；dev_sim compile（repo=`spf13/pflag`、ref=source_snapshot）→ deploy（service=`pflag-cidr-slice-interface`、env=`pflag-cidr-slice-interface-test`）→ test（suite=`pflag-cidr-slice-interface-regression`）。
4. `TODO-AB-PLATFORM`（ab_validate，用户要求）：仅 CI 通过后提交；baseline=未修改源码独立编译工件，candidate=CI 工件；metric=`cidr_flag_parse_p95_ms`、env=`pflag-cidr-slice-interface-ab`、traffic=10%。
5. `TODO-CD-PLATFORM`（cd_release，用户要求）：仅 CI+AB 成功后提交；service=`pflag-cidr-slice-interface`、env=`pflag-cidr-slice-interface-release`、strategy=`canary`；发布 CI+AB 验证过的同一工件。

依赖：`implement → ci_test → ab_validate → cd_release`；CD 依赖 CI 与 AB。

## 本地验证命令

```bash
go test -count=1 ./...
go build ./...
go test -count=1 -run 'IPNet' .
```

三条命令退出码均应为 0。

## 门禁结果

五项门禁（requirements_complete、acceptance_traceable、todos_traceable、dependencies_valid、policy_preserved）全部 `passed`，详见 `gate.json`。
