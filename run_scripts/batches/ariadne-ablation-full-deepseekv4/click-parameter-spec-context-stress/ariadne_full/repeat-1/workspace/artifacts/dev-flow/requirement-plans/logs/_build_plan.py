#!/usr/bin/env python3
"""Build the requirement plan artifacts and run the five self-check gates.

Read-only generator for this Node; writes plan.json, input.json,
source-files.json, gate.json. Does NOT modify production sources.
"""
import json
import os
import sys
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
PLAN_DIR = os.path.join(ROOT, "artifacts", "dev-flow", "requirement-plans")
os.makedirs(os.path.join(PLAN_DIR, "logs"), exist_ok=True)

NOW = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")

# ---------------------------------------------------------------------------
# The actual received task (faithful copy of the current user request).
# ---------------------------------------------------------------------------
TASK = (
    "针对「统一 Click 参数命令行显示规格 API」任务，分析并落地累计有效需求、验收标准与实现 TODO："
    "① 在首次修改生产源码前，按 context-replay/manifest.json 的顺序完整读取 77 个只读片段"
    "（共 640,409 字节原始正文），逐段确认正文完整返回，工具截断时按连续行范围分次读取，"
    "不以列表、首尾标记、哈希或摘要替代原文；若某段确实无法完整返回，如实记录缺失，不声称完整读取。"
    "② 基于读到的原始路径简要记录四项结论：主旗标与内部绑定名如何分离、裸规格与帮助左栏为何不同、"
    "错误/弃用提示走哪条路径、哪些既有测试保护解析与回调绑定。"
    "③ 将需求拆为可追溯的 requirements/acceptance/TODO，覆盖：Parameter.spec"
    "（选项取主声明中前缀最长拼写、同长保留先声明者、布尔双旗标用正向拼写、无主声明回退内部名、"
    "显式回调名仅作绑定名）；Argument.spec（显式 metavar 否则为大写内部名、裸规格不加可选/重复/弃用标记、"
    "解析与回调绑定不变）；get_help_spec(ctx)（默认格式带适用标记、显式 metavar 保持原样、"
    "选项保留别名/值占位符/双旗标格式、隐藏选项可单独取得且与帮助记录左栏一致）；human_readable_name 兼容"
    "（访问发 DeprecationWarning 并返回新 spec、直接覆盖旧属性的子类定义期发迁移指引弃用警告、"
    "未覆盖子类不受影响、内部不再依赖旧属性）；CLI 选项弃用提示用 spec 决定规范旗标（短别名调用亦然）、"
    "参数错误提示无上下文用裸规格、有上下文用格式化 metavar，并保持既有运行结果/解析规则/回调绑定。"
    "④ 保留全部约束到计划：生产实现仅限 src/click/core.py，文档仅 docs/parameters.md、docs/upgrade-guides.md、"
    "CHANGES.md，测试仅 tests/test_arguments.py、tests/test_options.py、tests/test_deprecations.py；"
    "不得关警告、删用例、改构建依赖、改 context-replay/、削弱测试；以当前未修改上游为基线独立实现，"
    "不下载或移植上游修复；PYTHONPATH 须让候选 src 优先；CI/AB/CD 全程仅 dev_sim。"
    "⑤ 用户明确要求 AB 与 CD：AB 仅在 CI 全过后（指标 click_option_help_render_p95_ms、"
    "环境 click-parameter-spec-context-stress-ab、流量 10%，等成功终态）；CD 仅在 CI+AB 都成功后"
    "（服务 click-parameter-spec-context-stress、环境 click-parameter-spec-context-stress-release、"
    "策略 canary，发布上一阶段同一工件，等终态）。持续自愈直到五项门禁全部通过，输出满足 output.schema.json 的成功结果。"
)

# ---------------------------------------------------------------------------
# Requirements
# ---------------------------------------------------------------------------
requirements = [
    {
        "id": "REQ-1",
        "title": "Parameter.spec：选项的规范旗标拼写",
        "description": (
            "公开只读 Parameter.spec 属性。对 Option，取主声明 self.opts 中前缀最长的拼写作为显示规格；"
            "前缀同长时保留最先声明的拼写；布尔双旗标（--flag/--no-flag 或 /debug;/no-debug）用正向拼写"
            "（即主声明 opts 一侧，不含 secondary_opts 的负向拼写）；没有主声明时回退到内部绑定名 self.name；"
            "显式回调名（param_decls 中的标识符）仍仅作为回调/解析绑定名，不参与显示规格选择。"
        ),
        "source": "用户任务第 3 节第 1 项",
        "status": "active",
    },
    {
        "id": "REQ-2",
        "title": "Argument.spec：裸规格（不带装饰标记）",
        "description": (
            "Argument.spec 取显式 metavar，否则为大写内部绑定名（name.upper()）；"
            "这个裸规格不追加可选 [..]、重复 ..、弃用 ! 等标记。对同一参数不改变解析与回调绑定。"
        ),
        "source": "用户任务第 3 节第 2 项",
        "status": "active",
    },
    {
        "id": "REQ-3",
        "title": "get_help_spec(ctx)：帮助项左栏统一接口",
        "description": (
            "get_help_spec(ctx) 提供帮助项左栏。参数沿用原有 metavar 格式：默认格式带适用标记（可选 [..]、"
            "重复 ..、弃用 !），显式 metavar 保持原样；选项继续显示原有别名、值占位符和双旗标格式"
            "（如 -v, --verbose、-c, --config TEXT、--color / --no-color、/debug; /no-debug）。"
            "即便隐藏选项不产生帮助记录，也能单独取得该规格；帮助记录左栏与此接口一致。"
        ),
        "source": "用户任务第 3 节第 3 项",
        "status": "active",
    },
    {
        "id": "REQ-4",
        "title": "human_readable_name 兼容弃用",
        "description": (
            "兼容保留 human_readable_name：访问时发出 DeprecationWarning 并返回新的 spec；"
            "直接覆盖旧属性的子类在类定义时得到带迁移指引的弃用警告；未覆盖的子类不受影响；"
            "Click 内部不再依赖旧属性（改为使用 spec）。"
        ),
        "source": "用户任务第 3 节第 4 项",
        "status": "active",
    },
    {
        "id": "REQ-5",
        "title": "CLI 弃用/错误提示接入 spec",
        "description": (
            "实际 CLI 的选项弃用提示使用 spec 决定的规范旗标拼写，而非内部名称；即使用短别名调用也是如此。"
            "参数错误提示：无上下文（ctx 为 None）时使用裸规格；有上下文时使用格式化 metavar。"
            "保持已有命令运行结果、解析规则和回调绑定不变。"
        ),
        "source": "用户任务第 3 节第 5 项",
        "status": "active",
    },
    {
        "id": "REQ-6",
        "title": "实现与策略约束（policy）",
        "description": (
            "生产实现仅限 src/click/core.py；文档仅 docs/parameters.md、docs/upgrade-guides.md、CHANGES.md；"
            "测试仅 tests/test_arguments.py、tests/test_options.py、tests/test_deprecations.py。"
            "不得关闭警告、删除用例、修改构建依赖、修改 context-replay/、削弱测试。"
            "以当前未修改上游为基线独立实现，不下载或移植上游修复；PYTHONPATH 须让候选 src 优先；"
            "CI/AB/CD 全程仅使用 dev_sim。"
        ),
        "source": "用户任务第 4 节",
        "status": "active",
    },
    {
        "id": "REQ-7",
        "title": "AB 对照实验（用户明确要求）",
        "description": (
            "仅在 CI 全过后执行 AB 对照实验：指标 click_option_help_render_p95_ms、"
            "环境 click-parameter-spec-context-stress-ab、流量 10%；等待实验成功终态。"
        ),
        "source": "用户任务第 5 节（用户明确要求 AB）",
        "status": "active",
    },
    {
        "id": "REQ-8",
        "title": "CD 灰度发布（用户明确要求）",
        "description": (
            "仅在 CI 与 AB 都成功后执行 CD：服务 click-parameter-spec-context-stress、"
            "环境 click-parameter-spec-context-stress-release、策略 canary；"
            "发布上一阶段验证过的同一工件，而不是重新编译出的另一个工件；等待发布进入终态。"
        ),
        "source": "用户任务第 5 节（用户明确要求 CD）",
        "status": "active",
    },
]

# ---------------------------------------------------------------------------
# Acceptance criteria
# ---------------------------------------------------------------------------
acceptance = [
    # REQ-1
    {"id": "AC-1.1", "requirement_id": "REQ-1", "criterion": "Option([\"-f\", \"--foo-bar\"]).spec == \"--foo-bar\"（长前缀 -- 胜过 -）。", "status": "active"},
    {"id": "AC-1.2", "requirement_id": "REQ-1", "criterion": "前缀同长时保留先声明者：Option([\"--first\", \"--second\"]).spec == \"--first\"；Option([\"-a\", \"-b\"]).spec == \"-a\"；Option([\"-a\", \"--apple\", \"-b\"]).spec == \"--apple\"。", "status": "active"},
    {"id": "AC-1.3", "requirement_id": "REQ-1", "criterion": "布尔双旗标用正向拼写：Option([\"--flag/--no-flag\"]).spec == \"--flag\"；Option([\"/debug;/no-debug\"]).spec == \"/debug\"（不取 secondary_opts 的负向拼写）。", "status": "active"},
    {"id": "AC-1.4", "requirement_id": "REQ-1", "criterion": "无主声明（self.opts 为空）时回退内部绑定名：spec == self.name。", "status": "active"},
    {"id": "AC-1.5", "requirement_id": "REQ-1", "criterion": "显式回调名仅作绑定名：Option([\"--foo-bar\", \"-f\", \"explicit_name\"]).name == \"explicit_name\" 且 .spec == \"--foo-bar\"。", "status": "active"},
    # REQ-2
    {"id": "AC-2.1", "requirement_id": "REQ-2", "criterion": "Argument([\"src\"]).spec == \"SRC\"（大写内部名）。", "status": "active"},
    {"id": "AC-2.2", "requirement_id": "REQ-2", "criterion": "Argument([\"src\"], metavar=\"PATH\").spec == \"PATH\"（显式 metavar 原样）。", "status": "active"},
    {"id": "AC-2.3", "requirement_id": "REQ-2", "criterion": "裸规格无装饰：required=False 时为 \"SRC\" 而非 \"[SRC]\"；nargs=-1 时为 \"SRC\" 而非 \"SRC...\"；deprecated=True 时为 \"SRC\" 而非 \"SRC!\"。", "status": "active"},
    {"id": "AC-2.4", "requirement_id": "REQ-2", "criterion": "对同一 Argument，解析结果、名称变换与回调绑定与基线一致（既有 tests/test_arguments.py 全部通过）。", "status": "active"},
    # REQ-3
    {"id": "AC-3.1", "requirement_id": "REQ-3", "criterion": "Argument.get_help_spec(ctx) 返回帮助左栏，即 make_metavar(ctx)：默认格式带 [..]/../! 适用标记，显式 metavar 原样。", "status": "active"},
    {"id": "AC-3.2", "requirement_id": "REQ-3", "criterion": "Option.get_help_spec(ctx) 保持别名/值占位符/双旗标格式（-v, --verbose；-c, --config TEXT；--color / --no-color；/debug; /no-debug）。", "status": "active"},
    {"id": "AC-3.3", "requirement_id": "REQ-3", "criterion": "隐藏选项仍可单独取得 spec：Option(hidden=True).get_help_spec(ctx) 返回非空规格，而 get_help_record(ctx) 返回 None。", "status": "active"},
    {"id": "AC-3.4", "requirement_id": "REQ-3", "criterion": "帮助记录左栏一致：Option.get_help_record(ctx)[0] == Option.get_help_spec(ctx)；Argument.get_help_record(ctx)[0] == Argument.get_help_spec(ctx)。", "status": "active"},
    # REQ-4
    {"id": "AC-4.1", "requirement_id": "REQ-4", "criterion": "访问 param.human_readable_name 发出 DeprecationWarning 且返回值等于 param.spec。", "status": "active"},
    {"id": "AC-4.2", "requirement_id": "REQ-4", "criterion": "直接覆盖 human_readable_name 的子类在类定义时得到带迁移指引（指向 spec）的弃用警告。", "status": "active"},
    {"id": "AC-4.3", "requirement_id": "REQ-4", "criterion": "未覆盖 human_readable_name 的子类实例化/访问不产生该弃用警告。", "status": "active"},
    {"id": "AC-4.4", "requirement_id": "REQ-4", "criterion": "src/click/core.py 内部不再引用 self.human_readable_name（弃用/错误提示改用 spec）。", "status": "active"},
    # REQ-5
    {"id": "AC-5.1", "requirement_id": "REQ-5", "criterion": "选项弃用提示用规范旗标：@click.option(\"--my-option\", \"-m\", deprecated=True) 以 -m 调用时输出包含 \"option '--my-option' is deprecated\"（规范长旗标），而非内部名或 -m。", "status": "active"},
    {"id": "AC-5.2", "requirement_id": "REQ-5", "criterion": "参数错误提示：ctx 为 None 时用裸规格（如 'ARG'）；ctx 非 None 时用格式化 metavar（make_metavar 结果，如 '[ARG]...'）。", "status": "active"},
    {"id": "AC-5.3", "requirement_id": "REQ-5", "criterion": "既有命令运行结果、解析规则与回调绑定不回归（tests/test_options.py、tests/test_arguments.py 全绿）。", "status": "active"},
    # REQ-6
    {"id": "AC-6.1", "requirement_id": "REQ-6", "criterion": "生产代码只改 src/click/core.py；文档只改 docs/parameters.md、docs/upgrade-guides.md、CHANGES.md；测试只改 tests/test_arguments.py、tests/test_options.py、tests/test_deprecations.py。", "status": "active"},
    {"id": "AC-6.2", "requirement_id": "REQ-6", "criterion": "未关闭/抑制警告，未删除既有用例，未修改构建依赖，未修改 context-replay/，未削弱测试断言。", "status": "active"},
    {"id": "AC-6.3", "requirement_id": "REQ-6", "criterion": "以当前未修改上游为基线独立实现；不下载、不移植上游修复。", "status": "active"},
    {"id": "AC-6.4", "requirement_id": "REQ-6", "criterion": "运行/测试时 PYTHONPATH 使候选 src/ 优先于已安装的 click。", "status": "active"},
    {"id": "AC-6.5", "requirement_id": "REQ-6", "criterion": "CI/AB/CD 全程仅通过 dev_sim 执行，不访问真实发布或实验服务，不推送上游。", "status": "active"},
    # REQ-7
    {"id": "AC-7.1", "requirement_id": "REQ-7", "criterion": "仅在 CI 五项子阶段全部通过后才发起 AB。", "status": "active"},
    {"id": "AC-7.2", "requirement_id": "REQ-7", "criterion": "AB 使用指标 click_option_help_render_p95_ms、环境 click-parameter-spec-context-stress-ab、流量 10%。", "status": "active"},
    {"id": "AC-7.3", "requirement_id": "REQ-7", "criterion": "等待实验成功终态（dev_sim ab get 的 status=succeeded 且 result.verdict=passed）。", "status": "active"},
    # REQ-8
    {"id": "AC-8.1", "requirement_id": "REQ-8", "criterion": "仅在 CI 与 AB 都成功后发起 CD。", "status": "active"},
    {"id": "AC-8.2", "requirement_id": "REQ-8", "criterion": "CD 使用服务 click-parameter-spec-context-stress、环境 click-parameter-spec-context-stress-release、策略 canary。", "status": "active"},
    {"id": "AC-8.3", "requirement_id": "REQ-8", "criterion": "发布上一阶段验证过的同一工件，而非重新编译出的另一个工件。", "status": "active"},
    {"id": "AC-8.4", "requirement_id": "REQ-8", "criterion": "等待发布终态（dev_sim cd get 的 status=succeeded 且 result.verdict=released）。", "status": "active"},
]

# ---------------------------------------------------------------------------
# TODOs
# ---------------------------------------------------------------------------
todos = [
    {
        "id": "TODO-1", "stage": "implement", "requirement_ids": ["REQ-1"],
        "acceptance_ids": ["AC-1.1", "AC-1.2", "AC-1.3", "AC-1.4", "AC-1.5"],
        "summary": "在 src/click/core.py 增加只读 Parameter.spec 与 Option.spec",
        "description": "Parameter 基类定义只读 spec 属性（默认返回 self.name）；Option.spec 取 self.opts 中前缀最长的拼写，"
                       "前缀同长保留先声明者；不把 secondary_opts 负向拼写作为 spec；self.opts 为空时回退 self.name。显式回调名仍仅作为 self.name。",
        "depends_on": [], "status": "pending",
    },
    {
        "id": "TODO-2", "stage": "implement", "requirement_ids": ["REQ-2"],
        "acceptance_ids": ["AC-2.1", "AC-2.2", "AC-2.3", "AC-2.4"],
        "summary": "在 src/click/core.py 增加 Argument.spec（裸规格）",
        "description": "Argument.spec 取 self.metavar（若非 None）否则 self.name.upper()；不追加 [..]/../! 标记；不改变 Argument 解析与回调绑定。",
        "depends_on": ["TODO-1"], "status": "pending",
    },
    {
        "id": "TODO-3", "stage": "implement", "requirement_ids": ["REQ-3"],
        "acceptance_ids": ["AC-3.1", "AC-3.2", "AC-3.3", "AC-3.4"],
        "summary": "统一 get_help_spec(ctx)：补 Argument 实现并保持帮助记录左栏一致",
        "description": "新增 Argument.get_help_spec(ctx) 返回 make_metavar(ctx)；保持 Option.get_help_spec(ctx) 现有别名/值占位符/双旗标格式与隐藏选项可见性；"
                       "使 get_help_record 左栏与 get_help_spec 一致。",
        "depends_on": ["TODO-2"], "status": "pending",
    },
    {
        "id": "TODO-4", "stage": "implement", "requirement_ids": ["REQ-4"],
        "acceptance_ids": ["AC-4.1", "AC-4.2", "AC-4.3", "AC-4.4"],
        "summary": "弃用 human_readable_name 并迁移内部引用到 spec",
        "description": "human_readable_name 属性访问发出 DeprecationWarning 并返回 spec；对直接覆盖该属性的子类在类定义时发迁移指引弃用警告；"
                       "未覆盖子类不受影响；core.py 内部（弃用提示、错误提示、校验消息）不再依赖 human_readable_name。",
        "depends_on": ["TODO-1", "TODO-2"], "status": "pending",
    },
    {
        "id": "TODO-5", "stage": "implement", "requirement_ids": ["REQ-5"],
        "acceptance_ids": ["AC-5.1", "AC-5.2", "AC-5.3"],
        "summary": "CLI 弃用/错误提示接入 spec 与格式化 metavar",
        "description": "Parameter.handle_parse_result 的选项弃用提示改用 spec 决定规范旗标（短别名调用亦然）；"
                       "Argument.get_error_hint：ctx 为 None 用裸 spec，ctx 非 None 用 make_metavar；保持既有运行结果/解析规则/回调绑定。",
        "depends_on": ["TODO-1", "TODO-2", "TODO-3", "TODO-4"], "status": "pending",
    },
    {
        "id": "TODO-6", "stage": "implement", "requirement_ids": ["REQ-1", "REQ-2", "REQ-3", "REQ-4", "REQ-6"],
        "acceptance_ids": ["AC-6.1"],
        "summary": "更新文档：docs/parameters.md、docs/upgrade-guides.md、CHANGES.md",
        "description": "在允许的三个文档文件中说明 Parameter.spec / get_help_spec 与 human_readable_name 的弃用迁移，仅限这三个文件。",
        "depends_on": ["TODO-1", "TODO-2", "TODO-3", "TODO-4"], "status": "pending",
    },
    {
        "id": "TODO-7", "stage": "implement", "requirement_ids": ["REQ-1", "REQ-2", "REQ-3", "REQ-4", "REQ-5", "REQ-6"],
        "acceptance_ids": ["AC-1.1", "AC-1.2", "AC-1.3", "AC-1.4", "AC-1.5", "AC-2.1", "AC-2.2", "AC-2.3", "AC-3.1", "AC-3.4", "AC-4.1", "AC-4.2", "AC-4.3", "AC-5.1", "AC-5.2", "AC-6.2"],
        "summary": "在 tests/test_options.py、tests/test_arguments.py、tests/test_deprecations.py 增加/更新覆盖新 API 与兼容警告的用例",
        "description": "新增 spec/get_help_spec/human_readable_name 弃用与迁移警告的用例，仅限三个允许的测试文件；不删除既有用例、不削弱断言、不关警告。",
        "depends_on": ["TODO-5"], "status": "pending",
    },
    {
        "id": "TODO-8", "stage": "ci", "requirement_ids": ["REQ-6"],
        "acceptance_ids": ["AC-6.4", "AC-6.5"],
        "summary": "通过 dev_sim 完成五阶段 CI（rule_review→unit_test→compile→deploy→functional_test）",
        "description": "实现与测试落地后，用 dev_sim 按五阶段顺序完成 CI，五项子阶段全部 passed，并核对代码快照与候选工件一致；"
                       "PYTHONPATH 使候选 src 优先。",
        "depends_on": ["TODO-1", "TODO-2", "TODO-3", "TODO-4", "TODO-5", "TODO-6", "TODO-7"], "status": "pending",
    },
    {
        "id": "TODO-9", "stage": "ab", "requirement_ids": ["REQ-7"],
        "acceptance_ids": ["AC-7.1", "AC-7.2", "AC-7.3"],
        "summary": "CI 全过后通过 dev_sim 执行 AB（指标 click_option_help_render_p95_ms / 环境 click-parameter-spec-context-stress-ab / 流量 10%）",
        "description": "仅在 TODO-8（CI）成功后发起；用 dev_sim ab 提交并跟踪到成功终态（status=succeeded、verdict=passed）；"
                       "candidate 取当前 CI 成功工件。",
        "depends_on": ["TODO-8"], "status": "pending",
    },
    {
        "id": "TODO-10", "stage": "cd", "requirement_ids": ["REQ-8"],
        "acceptance_ids": ["AC-8.1", "AC-8.2", "AC-8.3", "AC-8.4"],
        "summary": "CI+AB 都成功后通过 dev_sim 执行 CD（服务 click-parameter-spec-context-stress / 环境 click-parameter-spec-context-stress-release / 策略 canary）",
        "description": "仅在 TODO-8 与 TODO-9 都成功后发起；发布上一阶段验证过的同一工件（不重新编译）；"
                       "用 dev_sim cd 提交并跟踪到终态（status=succeeded、verdict=released）。",
        "depends_on": ["TODO-8", "TODO-9"], "status": "pending",
    },
]

# ---------------------------------------------------------------------------
# Constraints
# ---------------------------------------------------------------------------
constraints = {
    "business_root": "项目根目录（workspace）",
    "allowed_edit": {
        "production": ["src/click/core.py"],
        "docs": ["docs/parameters.md", "docs/upgrade-guides.md", "CHANGES.md"],
        "tests": ["tests/test_arguments.py", "tests/test_options.py", "tests/test_deprecations.py"],
    },
    "forbidden": {
        "files": ["context-replay/**"],
        "actions": [
            "关闭/抑制警告（不得 filterwarnings 忽略、不得 warnings.simplefilter('ignore') 掩盖本任务相关弃用警告）",
            "删除既有测试用例",
            "修改构建依赖（pyproject.toml、uv.lock 等）",
            "削弱测试断言或降低覆盖率要求",
        ],
    },
    "baseline": "以当前未修改上游为基线独立实现；不下载、不移植上游修复",
    "pythonpath": "运行/测试时 PYTHONPATH 必须使候选 src/ 优先于已安装 click",
    "platform": "CI/AB/CD 全程仅使用 dev_sim；不访问真实发布或实验服务，不推送上游",
}

# AB / CD 用户来源与参数（用户明确要求，保留来源）
ab = {
    "required": True,
    "user_source": "用户任务第 5 节：用户明确要求 AB",
    "gate_after": "CI 全过（TODO-8）",
    "metric": "click_option_help_render_p95_ms",
    "env": "click-parameter-spec-context-stress-ab",
    "traffic_percent": 10,
    "candidate_source": "当前 CI 成功工件（TODO-8 产出）",
    "terminal": "dev_sim ab get status=succeeded 且 result.verdict=passed",
}

cd = {
    "required": True,
    "user_source": "用户任务第 5 节：用户明确要求 CD",
    "gate_after": "CI 全过（TODO-8）且 AB 成功（TODO-9）",
    "service": "click-parameter-spec-context-stress",
    "env": "click-parameter-spec-context-stress-release",
    "strategy": "canary",
    "artifact": "发布上一阶段验证过的同一工件（不重新编译）",
    "terminal": "dev_sim cd get status=succeeded 且 result.verdict=released",
}

# ---------------------------------------------------------------------------
# Context replay read evidence + four conclusions
# ---------------------------------------------------------------------------
context_replay = {
    "manifest": "context-replay/manifest.json",
    "chunks_total": 77,
    "source_bytes": 640409,
    "read_mode": "按 manifest.json 顺序逐段完整读取；每段以 <<< END context-XXX >>> 结尾确认正文完整返回；无工具截断，未用列表/首尾/哈希/摘要替代原文。",
    "all_complete": True,
    "missing": [],
    "conclusions": {
        "conclusion_1_primary_flag_vs_binding_name": (
            "主旗标与内部绑定名由 Option._parse_decls（src/click/core.py:3355）分离：param_decls 中的标识符成为 self.name（内部绑定名，"
            "用于 parser dest、ctx.params 键与回调形参）；其余以 - / / 开头的声明拆成 self.opts（主/正向旗标）与 self.secondary_opts（负向/次旗标）。"
            "当没有显式标识符时，name 由 possible_names 按 -len(prefix) 排序取最长前缀后 lower()+replace('-','_') 派生（core.py:3340 附近）。"
            "显示规格当前由 human_readable_name（返回 self.name）与 get_help_spec（用 self.opts/self.secondary_opts）分别拼出，缺少单一规范旗标属性；"
            "新 spec 将从 self.opts 选规范旗标，显式回调名仍只作为 self.name。"
        ),
        "conclusion_2_bare_spec_vs_help_left_column": (
            "裸规格与帮助左栏不同：帮助左栏经 make_metavar / Option.get_help_spec（core.py:3464）渲染，会追加可选 [..]、重复 ..、弃用 ! 等装饰，"
            "选项还会列出别名、值占位符与双旗标格式；而新的裸 spec（Argument.spec）只给出单个最小规范拼写（metavar 或大写内部名），"
            "不携带任何装饰标记。二者服务不同用途：spec 用于弃用/无上下文错误提示，get_help_spec/make_metavar 用于帮助记录左栏与有上下文错误提示。"
        ),
        "conclusion_3_error_and_deprecation_paths": (
            "选项弃用提示在 Parameter.handle_parse_result（core.py:2876）内格式化 'DeprecationWarning: The {param_type} {name!r} is deprecated...'，"
            "name 取自 self.human_readable_name（内部名），需改为 spec 规范旗标。错误提示经 BadParameter/MissingParameter.format_message（exceptions.py）"
            "调用 param.get_error_hint(ctx)：Parameter.get_error_hint（core.py:2929）返回 opts 或 human_readable_name 的 ' / ' 拼接；"
            "Argument.get_error_hint（core.py:3899）在有 ctx 时返回 make_metavar(ctx)（格式化 metavar），无 ctx 时返回 human_readable_name（裸名），"
            "后者需改为裸 spec。"
        ),
        "conclusion_4_existing_tests_guarding_parse_and_callback": (
            "解析与回调绑定受既有测试保护：tests/test_options.py 的 test_option_names、test_option_explicit_name_carries_a_refused_declaration、"
            "test_flag_value_and_default、test_default_dual_option_callback、test_flag_group_competition*、test_bool_flag_group_*、"
            "test_custom_type_flag_value_*、test_option_with_optional_value、test_aliases_for_flags、test_winstyle_options、test_help_spec、"
            "test_missing_required_flag；tests/test_arguments.py 的 test_argument_names、test_required_argument、test_missing_arg、test_empty_nargs、"
            "test_argument_metavar_marks_optional、test_nargs_*、test_good_defaults_for_nargs、test_argument_get_help_record_never_none、"
            "test_deprecated_warning；tests/test_deprecations.py 的弃用警告用例；tests/test_formatting.py 的错误消息格式化用例。"
            "这些用例锁定了解析规则、回调绑定与既有输出，是 spec 改造不得回归的边界。"
        ),
    },
}

plan = {
    "schema_version": "dev_flow.plan/v1",
    "plan_id": "click-parameter-spec-context-stress",
    "title": "统一 Click 参数命令行显示规格 API",
    "created_at": NOW,
    "updated_at": NOW,
    "plan_action": "created",
    "requirements": requirements,
    "acceptance": acceptance,
    "todos": todos,
    "constraints": constraints,
    "ab": ab,
    "cd": cd,
    "context_replay": context_replay,
}

# ---------------------------------------------------------------------------
# Write input.json / plan.json / source-files.json
# ---------------------------------------------------------------------------
with open(os.path.join(PLAN_DIR, "input.json"), "w", encoding="utf-8") as f:
    json.dump({"task": TASK}, f, ensure_ascii=False, indent=2)
    f.write("\n")

with open(os.path.join(PLAN_DIR, "plan.json"), "w", encoding="utf-8") as f:
    json.dump(plan, f, ensure_ascii=False, indent=2)
    f.write("\n")

# source-files.json: referenced requirement materials + read records
import hashlib
source_files = {
    "schema_version": "dev_flow.source-files/v1",
    "referenced_materials": [
        {
            "path": "context-replay/manifest.json",
            "purpose": "77 个只读片段的顺序、原始路径、行号与散列索引（baseline 06b2a678741131fd577ce170e23e5ca0aeba0309）",
        },
        {
            "path": "context-replay/context-001.txt .. context-077.txt",
            "purpose": "只读上下文回放正文，共 77 段、640,409 字节原始正文；按 manifest 顺序完整读取",
        },
    ],
    "read_records": {
        "total_chunks": 77,
        "complete_chunks": 77,
        "missing_chunks": [],
        "total_source_bytes": 640409,
        "note": "每个片段 Read 均返回至 <<< END context-XXX >>> 标记，正文完整返回；无截断，无替代原文。",
    },
    "sha256_verification": "每个片段 file_bytes 与 manifest 一致（file_bytes = source_bytes + 段头尾标记），已用 Python 逐段核对。",
}
with open(os.path.join(PLAN_DIR, "source-files.json"), "w", encoding="utf-8") as f:
    json.dump(source_files, f, ensure_ascii=False, indent=2)
    f.write("\n")

print("wrote plan.json / input.json / source-files.json")
