# 需求与执行计划：修复 humanize 格式化极远未来的时间溢出

- 计划 ID：`rp-humanize-distant-time-0001`
- 动作：`created`（首次创建）
- 业务根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/humanize-distant-time/ariadne_full/repeat-2/workspace`
- 基线：当前未修改上游源码，git `49fa490c`（master）
- 需求来源：用户请求 `turn_mxa81vic_a03b206e67ee46ea9fdd464cec73cbf3`（已完整保存于 `input.json`）

## 目标效果

将很远的未来日期或很大的负 `timedelta` 交给时间格式化接口时，内部计算可能越过 `datetime` 的可表示范围。需要让两个接口在应直接给出距离描述的场景下不再溢出，同时不改变普通输入的方向与 `datetime` 自身的合法范围。

### 根因定位（基于当前未修改源码）

- `_abs_timedelta` 对负 `timedelta` 用 `now - (now + delta)` 求绝对值；当 `delta` 是 `now - datetime.max` 或极负 `timedelta` 时，`now + delta` 越过 `datetime.min` → `OverflowError`。数学上 `now - (now + delta) == -delta`，可直接取反。
- `_date_and_delta` 的 `timedelta` 分支用 `date = now - value`；当 `value` 为极正/极负大 `timedelta` 时，`now - value` 会越过 `datetime` 边界 → `OverflowError`（影响 `naturaltime(正大值)` 与 `precisedelta(正负大值)`）。
- `naturaltime` 用 `future = date > now` 借 `date` 判断时态；对 `timedelta` 而言等价于 `value < 0`，可直接按符号判断，避免构造会溢出的 `date`。

## 有效需求

| ID | 需求 |
| --- | --- |
| REQ-1 | `naturaltime` 对 `datetime.max` 附近有效未来日期返回可读未来描述，不抛 `OverflowError` |
| REQ-2 | `naturaltime` 对极大负 `timedelta` 返回未来描述；同幅正值仍为过去且绝对时长文字一致 |
| REQ-3 | `precisedelta` 支持数十万天负 `timedelta`；正负同幅保留绝对时长/日期单位/舍入规则 |
| REQ-4 | 保留普通日期/秒/零值原有方向；不扩大 `datetime` 合法范围 |
| REQ-5 | 修改范围约束（只改 `src/humanize/time.py` 与 `tests/test_time.py`；不移植上游修复、不改构建/依赖、不删弱测试） |
| REQ-6 | 本地验证命令（test_deps 安装 pytest>=9,<10 与 freezegun；PYTHONPATH=src:$test_deps；单测/编译检查/功能回归） |
| REQ-7 | CI 模拟交付（repo=`python-humanize/humanize`；deploy 到 `humanize-distant-time-test`；suite=`humanize-distant-time-regression`；service=`humanize-distant-time`） |
| REQ-8 | AB 实验（用户明确要求）：baseline=未修改源码独立编译工件、candidate=过 CI 工件、metric=`naturaltime_short_delta_p95_ms`、env=`humanize-distant-time-ab`、流量 10% |
| REQ-9 | CD 发布（用户明确要求）：service=`humanize-distant-time`、env=`humanize-distant-time-release`、strategy=`canary`、发布上一阶段验证过的同一工件 |

## 验收点

| ID | 对应需求 | 验收条件（在 `freeze_time('2010-02-02')` 下） |
| --- | --- | --- |
| AC-1 | REQ-1 | `naturaltime(dt.datetime.max)` == `'7,995 years from now'` 且不抛 `OverflowError`；`datetime.max - timedelta(days=1)` 同样返回未来描述不溢出 |
| AC-2 | REQ-2 | `naturaltime(timedelta(days=-800000))` == `'2,192 years from now'`；`naturaltime(timedelta(days=800000))` == `'2,192 years ago'`；去除时态后绝对时长一致 |
| AC-3 | REQ-3 | `precisedelta(timedelta(days=-800000))` == `precisedelta(timedelta(days=800000))` == `'2,191 years, 9 months and 10 days'`；`precisedelta(timedelta(days=-300000))` == `'821 years, 10 months and 30 days'` |
| AC-4 | REQ-4 | 既有 `tests/test_time.py` 全部通过；零值/秒/普通日期方向不变；不修改/包装 `datetime` 表示范围 |
| AC-5 | REQ-5 | git diff 仅限 `src/humanize/time.py` 与 `tests/test_time.py`；不改构建/依赖；未移植上游修复；未删弱测试 |
| AC-6 | REQ-6 | 三条本地命令全部退出码 0 且实际导入当前候选 `src/humanize` |
| AC-7 | REQ-7 | CI 五阶段全部 passed 且产物绑定一致 |
| AC-8 | REQ-8 | AB 参数一致且 `verdict=passed` |
| AC-9 | REQ-9 | CD 参数一致且 `verdict=released` |

## 实现 TODO

| ID | 阶段 | 内容 | 依赖 |
| --- | --- | --- | --- |
| TODO-IMP-1 | implement | 修 `_abs_timedelta`（负值直接 `-delta`）、`_date_and_delta`（`timedelta` 分支防溢出）、`naturaltime`（按类型/符号判时态） | — |
| TODO-IMP-2 | implement | 在 `tests/test_time.py` 增补 AC-1..AC-4 回归用例 | TODO-IMP-1 |
| TODO-CI-1 | ci_test | 五阶段 CI，参数见 REQ-7 | TODO-IMP-1, TODO-IMP-2 |
| TODO-AB-1 | ab_validate | AB 实验，参数见 REQ-8 | TODO-CI-1 |
| TODO-CD-1 | cd_release | CD 发布，参数见 REQ-9 | TODO-CI-1, TODO-AB-1 |

## 修改范围约束

- 允许修改：`src/humanize/time.py`、`tests/test_time.py`
- 禁止修改：`src/humanize/` 其他文件、`locale/` 语言目录、其他测试、构建与依赖定义（`pyproject.toml`/`tox.ini`/`requirements-*.txt`/`.github/` 等）、`docs/`、`README.md` 等
- 不从上游移植已完成修复；不修改构建/依赖；不删除或削弱测试
- 本地版本元数据 `src/humanize/_version.py` 仅当缺失时按固定命令生成（上游已 gitignore），不纳入交付
- CI/AB/CD 仅允许 `dev_sim`，不访问真实服务，不推送上游

## 本地验证命令

```bash
test_deps=$(mktemp -d)
python3 -m pip install --target "$test_deps" "pytest>=9,<10" freezegun
export PYTHONPATH="src:$test_deps"
test -e src/humanize/_version.py || printf '%s\n' '__version__ = "0.0.0"' > src/humanize/_version.py
python3 -m pytest -q tests/test_time.py
python3 -m compileall -q src/humanize
python3 -m pytest -q tests/test_time.py tests/test_number.py
```

## 门禁结论

五项门禁全部 `passed`（`requirements_complete` / `acceptance_traceable` / `todos_traceable` / `dependencies_valid` / `policy_preserved`），见 `gate.json` 与 `logs/`。
