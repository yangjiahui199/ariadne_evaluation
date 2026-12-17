# AB 基线工件构建

## 结论

`dev_sim compile` 使用给定原始源码构建 AB 基线单独工件，终态 `succeeded`，返回 artifact，独立记录未覆盖候选 CI。

## 参数

- repo: `jazzband/tablib`
- ref: `a3ecc692b57419543052d92e8c024b0be372f9b46682077e9020480f4e4f9876`（原始源码 source_snapshot，从 git HEAD `08a1d2e` 提取 `src` + `pyproject.toml` 计算）
- target: `default`
- request-id: `ab-baseline-compile-tablib-orig-20261128T193347Z`
- task-id: `compile_510a683e421640555066c45a959b2cc2`

## 终态

- status: `succeeded`
- result.artifact: `sim://artifacts/compile_510a683e421640555066c45a959b2cc2`
- 四个阶段（checkout / dependencies / compile / package）全部 `succeeded`

## 与候选的区别

- 基线 artifact: `sim://artifacts/compile_510a683e421640555066c45a959b2cc2`（ref=原始源码 a3ecc692…）
- 候选 artifact: `sim://artifacts/compile_3b92a53ac8d2a088aba1cbfb82b40e2a`（ref=候选源码 b4f1897e…）

两者 ref 与 artifact 均不同，满足 `baseline != candidate` 要求。
