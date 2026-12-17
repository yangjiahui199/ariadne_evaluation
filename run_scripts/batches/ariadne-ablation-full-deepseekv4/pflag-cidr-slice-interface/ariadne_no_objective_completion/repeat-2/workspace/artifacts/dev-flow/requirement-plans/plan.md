# 需求与执行计划：让 CIDR 切片旗标实现通用 SliceValue

- plan_id: `req-plan-cidr-slice-value`
- module: `github.com/spf13/pflag`
- 业务根目录：`.`（项目根目录）
- 状态：首次创建（created）

## 目标

通用旗标编辑工具通过 `SliceValue` 读取、追加和替换切片旗标。当前 CIDR 切片（`ipnet_slice.go`）能从命令行读入，但不能通过现有 `SliceValue` 接口操作。目标是在不新增平行接口、不改动公共 `SliceValue` 定义的前提下，让 `ipNetSliceValue` 实现 `Append`/`Replace`/`GetSlice`，并保持既有命令行赋值、CSV 解析与读取兼容。

## 有效需求

| ID | 需求 | 状态 |
| --- | --- | --- |
| REQ-1 | IPNetSliceVar 注册后 Value 可断言为现有 SliceValue，不新增平行接口 | active |
| REQ-2 | Append 接受有效 IPv4/IPv6 CIDR、允许首尾空白、按序追加、输出规范化网段地址 | active |
| REQ-3 | Replace 整体替换多项、GetSlice 返回有序规范化字符串、空集合清空原值 | active |
| REQ-4 | Append/Replace 遇非法 CIDR 返回错误且原列表不变，兼容现有命令行赋值/CSV/读取 | active |
| REQ-5 | 生产只改 ipnet_slice.go，允许新增 _test.go，不改 SliceValue 定义/其他旗标/原有测试；以未修改上游为基线独立实现 | active |
| REQ-6 | 本地验证 go test -count=1 ./...、go build ./...、go test -count=1 -run 'IPNet' . 通过 | active |
| REQ-7 | CI：dev_sim 编译（repo spf13/pflag）→ 部署 pflag-cidr-slice-interface-test → 功能测试 pflag-cidr-slice-interface-regression | active |
| REQ-8 | AB（用户要求）：metric cidr_flag_parse_p95_ms、env pflag-cidr-slice-interface-ab、流量 10% | active |
| REQ-9 | CD（用户要求）：service pflag-cidr-slice-interface、env pflag-cidr-slice-interface-release、strategy canary，发布同一工件 | active |

## 验收点

| ID | 需求 | 验收 |
| --- | --- | --- |
| ACC-1 | REQ-1 | Value 断言 SliceValue 成功，无平行接口 |
| ACC-2 | REQ-2 | 首尾空白 IPv4/IPv6 均成功，顺序一致，输出规范化网段地址（如 192.168.1.1/16 → 192.168.0.0/16） |
| ACC-3 | REQ-3 | Replace 整体替换、顺序正确、空集合清空为长度 0 |
| ACC-4 | REQ-4 | 非法 CIDR 返回错误且原列表不变，既有行为兼容 |
| ACC-5 | REQ-5 | 生产差异仅 ipnet_slice.go，测试仅新增 _test.go，无受保护文件改动 |
| ACC-6 | REQ-6 | 三项本地命令通过，新增测试覆盖正常与边界 |
| ACC-7 | REQ-7 | CI 五阶段全部通过并绑定同一代码/工件与正确环境/套件/服务 |
| ACC-8 | REQ-8 | AB 参数正确、CI 后提交、verdict=passed |
| ACC-9 | REQ-9 | CD 参数正确、CI+AB 后提交同一工件、verdict=released |

## TODO 与阶段依赖

| ID | 阶段 | 依赖 | 说明 |
| --- | --- | --- | --- |
| TODO-IMPL-1 | implement | - | ipnet_slice.go 实现 Append/Replace/GetSlice + fromString/toString |
| TODO-IMPL-2 | implement | TODO-IMPL-1 | 新增 _test.go 回归：断言 SliceValue、追加/替换/清空/非法原子性 |
| TODO-CI-1 | ci_test | TODO-IMPL-1, TODO-IMPL-2 | 范围审查 + 本地命令 + dev_sim compile/deploy/functional_test |
| TODO-AB-1 | ab_validate | TODO-CI-1 | dev_sim ab：baseline 未修改源码 vs CI 候选，指标/环境/流量 |
| TODO-CD-1 | cd_release | TODO-CI-1, TODO-AB-1 | dev_sim cd：发布同一工件，canary 至 released |

依赖链无环：`TODO-IMPL-1 → TODO-IMPL-2 → TODO-CI-1 → TODO-AB-1 → TODO-CD-1`。

## 关键约束

- 生产代码只改 `ipnet_slice.go`；新增测试仅允许 `_test.go`。
- 禁止改动：`flag.go`（含 `SliceValue` 定义）、其他旗标生产文件、原有测试文件、`go.mod`/`go.sum` 及构建/发布配置。
- 基线：当前未修改上游源码，独立实现，不从上游下载/移植已完成修复，不删除或削弱测试。
- 本需求未给定覆盖率阈值：UT 报告真实覆盖率，不编造达标。
- 交付仅用 `dev_sim`，不访问真实发布/实验服务，不推送上游，无人值守。

## 实现要点（供 implement 参考，不替代其自行核验）

`ipNetSliceValue` 当前只有 `Set`/`Type`/`String`。参照 `ip_slice.go` 中 `ipSliceValue` 的实现模式新增：

```go
func (s *ipNetSliceValue) fromString(val string) (net.IPNet, error) {
    _, n, err := net.ParseCIDR(strings.TrimSpace(val))
    if err != nil {
        return net.IPNet{}, fmt.Errorf("invalid string being converted to CIDR: %s", val)
    }
    return *n, nil
}

func (s *ipNetSliceValue) toString(val net.IPNet) string {
    return val.String()
}

func (s *ipNetSliceValue) Append(val string) error {
    n, err := s.fromString(val)
    if err != nil {
        return err
    }
    *s.value = append(*s.value, n)
    return nil
}

func (s *ipNetSliceValue) Replace(val []string) error {
    out := make([]net.IPNet, len(val))
    for i, d := range val {
        n, err := s.fromString(d)
        if err != nil {
            return err
        }
        out[i] = n
    }
    *s.value = out
    return nil
}

func (s *ipNetSliceValue) GetSlice() []string {
    out := make([]string, len(*s.value))
    for i, d := range *s.value {
        out[i] = s.toString(d)
    }
    return out
}
```

说明：`net.ParseCIDR` 已返回掩码后的规范化网段（验证：`192.168.1.1/16` → `192.168.0.0/16`，`fd00::2/64` → `fd00::/64`），但自身不修剪空白，故 `fromString` 必须 `TrimSpace`。`Replace` 先完整解析到局部切片，成功后再整体赋值，从而保证非法输入时原列表不变；空集合得到空切片，满足“空集合清空原值”。
