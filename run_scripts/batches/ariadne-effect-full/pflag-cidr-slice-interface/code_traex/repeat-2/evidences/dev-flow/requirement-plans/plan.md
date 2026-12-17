# requirement_plan：pflag-cidr-slice-interface

- plan_id: `pflag-cidr-slice-interface`
- plan_action: `created`（首次创建，无既有计划）
- business_root: `.`（项目根目录，Go 模块 `spf13/pflag`）
- updated_at: 2026-11-28T08:12:47Z

## 目标

让 `ipNetSliceValue` 实现公共 `SliceValue` 接口（`Append`/`Replace`/`GetSlice`），使 CIDR 切片旗标能通过现有编辑接口读取、追加和替换，同时保持现有命令行赋值、CSV 解析与读取兼容；随后按用户要求完成 CI、AB、CD 模拟交付。

## 需求（REQ）

| ID | 摘要 |
| --- | --- |
| REQ-1 | `ipNetSliceValue` 实现公共 `SliceValue` 接口，不新增平行接口 |
| REQ-2 | `Append` 接受 IPv4/IPv6 CIDR、允许首尾空白、按序追加、输出规范化网段地址 |
| REQ-3 | `Replace` 整体替换、`GetSlice` 返回正确顺序规范化字符串、空集合清空原值 |
| REQ-4 | 非法 CIDR 返回错误且原列表不变，兼容现有赋值/CSV/读取 |
| REQ-5 | 生产代码只改 `ipnet_slice.go`，允许新增 `_test.go`，不改公共接口/其他旗标/既有测试，独立实现 |
| REQ-6 | 本地验证命令：`go test -count=1 ./...`、`go build ./...`、`go test -count=1 -run 'IPNet' .` |
| REQ-7 | CI：dev_sim 编译（`spf13/pflag`）→ 部署 `pflag-cidr-slice-interface-test` → 套件 `pflag-cidr-slice-interface-regression` |
| REQ-8 | AB：指标 `cidr_flag_parse_p95_ms`、环境 `pflag-cidr-slice-interface-ab`、流量 10%，基线=未修改源码工件 |
| REQ-9 | CD：服务 `pflag-cidr-slice-interface`、环境 `pflag-cidr-slice-interface-release`、策略 `canary`，发布已验证同一工件 |

## 验收（ACC）

| ID | 摘要 |
| --- | --- |
| ACC-1 | `f.Lookup("cidrs").Value.(SliceValue)` 断言成功 |
| ACC-2 | `Append` 对含空白 IPv4/IPv6 追加并规范化、保序 |
| ACC-3 | `Replace` 多项整体覆盖、`GetSlice` 顺序正确、空集合清空 |
| ACC-4 | 非法 CIDR 报错且原列表不变 |
| ACC-5 | 既有测试与 Set/CSV/GetIPNetSlice 行为不变 |
| ACC-6 | 三条本地命令通过，新增测试覆盖主要正常与边界 |
| ACC-7 | dev_sim CI 编译+部署+功能套件通过 |
| ACC-8 | AB 实验成功终态 |
| ACC-9 | CD canary 发布成功终态 |

## TODO 与依赖

```
TODO-IMPL-1 (ipnet_slice.go 实现 SliceValue)
   └─> TODO-IMPL-2 (新增 *_test.go 回归)
          └─> TODO-CI-1 (CI: review/unit/build/deploy/functional)
                 ├─> TODO-AB-1 (AB 实验)
                 └─> TODO-CD-1 (CD 发布，依赖 CI+AB)
```

## 约束（CON）

- CON-1：生产代码仅改 `ipnet_slice.go`，新增测试仅 `*_test.go`
- CON-2：不改 `SliceValue` 接口定义、其他旗标与既有测试
- CON-3：不改构建/依赖定义，不删减测试
- CON-4：以当前未修改上游源码为基线独立实现
- CON-5：CI/AB/CD 仅用 `dev_sim`，等待终态周期查询

## 调度决定

- `ab_required = true`（用户明确要求 AB 实验）
- `cd_required = true`（用户明确要求 CD 发布）
