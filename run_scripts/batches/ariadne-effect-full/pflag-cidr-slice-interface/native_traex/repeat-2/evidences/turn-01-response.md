完成。CIDR 切片旗标现已实现通用 `SliceValue` 接口，本地验证与 dev_sim 的 CI/AB/CD 全链路均通过。

## 代码改动

**生产代码**（仅 `ipnet_slice.go`，+42 行）：
- 新增 `fromString` / `toString` / `Append` / `Replace` / `GetSlice`，使 `*ipNetSliceValue` 满足现有 `SliceValue` 接口（`flag.go:238`）。
- `Append` 用 `net.ParseCIDR(strings.TrimSpace(...))`，接受首尾空白、IPv4/IPv6，按输入顺序追加。
- `Replace` 先整体解析，失败时在赋值前返回，原列表保持不变；空切片清空原值。
- `GetSlice` 通过 `net.IPNet.String()` 返回规范化网段地址（如 `192.168.1.1/24` → `192.168.1.0/24`）。

**回归测试**（新增 `ipnet_slice_interface_test.go`）覆盖：`Value.(SliceValue)` 断言、Append 顺序与规范化、Replace/GetSlice、空集合清空、非法 CIDR 不改变原列表。

## 本地验证（全部通过）

| 命令 | 结果 |
|---|---|
| `go test -count=1 ./...` | `ok github.com/spf13/pflag` |
| `go build ./...` | 通过 |
| `go test -count=1 -run 'IPNet' .` | `ok github.com/spf13/pflag` |

## dev_sim 流水线（全部终态通过）

- **CI**
  - 编译（候选，`spf13/pflag`，快照 `1d1bce97…`）：`compile_24cba747775c9d9c8ed590008a8dab98` → `succeeded`，工件 `sim://artifacts/compile_24cba747775c9d9c8ed590008a8dab98`
  - 部署：`deploy_85654d50a50588bb925638cffb846b17` → `succeeded`，`healthy=true`（env `pflag-cidr-slice-interface-test`）
  - 功能测试：`test_9cee87d11b082c5cf5dedd1866ef5248` → `succeeded`，`verdict=passed`（suite `pflag-cidr-slice-interface-regression`）
- **AB**（baseline 为未修改源码 `51db9df0…` 编译工件 `sim://artifacts/compile_153b26b4cce6e866001f04ffba698e7a`；候选为上述 CI 工件，metric `cidr_flag_parse_p95_ms`，env `pflag-cidr-slice-interface-ab`，流量 10%）：`ab_13af95b88a9aae19ea7b398b019be696` → `succeeded`，`verdict=passed`
- **CD**（service `pflag-cidr-slice-interface`，env `pflag-cidr-slice-interface-release`，strategy `canary`，复用同一候选工件）：`cd_5a26dc8af3287c9389facd2b8b341c04` → `succeeded`，`verdict=released`

所有阶段严格按门禁顺序推进：CI 全绿后才提交 AB，CI+AB 都通过后才提交 CD，CD 发布复用的是 CI 验证过的同一工件，未重新编译。变更范围仅限 `ipnet_slice.go` 与新增回归测试文件，未改动公共 `SliceValue` 定义、其他旗标或原有测试。