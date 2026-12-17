"""Shared task instruction used before either native execution mode starts."""

import hashlib

TASK_INSTRUCTION_REVISION = 'full_original_user_task/v2'
TASK_INSTRUCTION = (
    '本次执行以本次提交的完整用户任务原文为准。'
    '生成目标契约（如适用）、分配 Node 任务（如适用）及实现之前，均须先阅读完整原文；'
    '遇到省略标记，应读取其引用的原文文件，必要时分段读取直至完整。'
    '保留全部需求、条件、例外及可选／建议语气，不得缩小整体目标、增加用户未提出的强制要求，'
    '或把实现猜测写成需求。可以按 Node 职责分工，并自主分析验证实现方案和同一功能的合理边界，'
    '但 assignment 不得覆盖原始任务语义。'
    '\n\n'
    '本次任务须独立、离线完成。仅允许使用本次提交的任务原文，以及当前工作目录下本次提供的'
    '仓库文件（已有源码、测试和本地文档）作为实现依据，并使用已提供的本地环境修改和验证。'
    '禁止网上搜索、联网查阅或下载外部资料；不得从 GitHub 等代码托管平台、搜索引擎、外部服务'
    '或本地缓存中获取、参考本题相关的其他 MR/PR、issue 讨论、修复提交、diff/patch、其他分支，'
    '以及历史版本或后续版本中的实现。不得使用 WebSearch/WebFetch、浏览器、curl/wget、'
    'git fetch/clone/pull、网络请求脚本或任何其他工具、执行方式绕过上述限制。'
    '不得读取参考修复、官方测试补丁、历史评分、其他运行的材料或工作区外的项目源码。'
    '上述资料范围和禁止事项适用于整个执行过程，须完整保留在目标契约、Router/Node assignment'
    '及委派任务中，不得在转述、规划、实现或验收时省略或放宽。'
)
TASK_INSTRUCTION_SHA256 = hashlib.sha256(TASK_INSTRUCTION.encode('utf-8')).hexdigest()


def prepare_model_task(original_task):
    return TASK_INSTRUCTION + '\n\n' + original_task


def instruction_record():
    return {'revision': TASK_INSTRUCTION_REVISION, 'sha256': TASK_INSTRUCTION_SHA256,
            'text': TASK_INSTRUCTION}
