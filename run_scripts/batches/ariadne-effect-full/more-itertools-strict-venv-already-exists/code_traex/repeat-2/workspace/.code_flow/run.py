#!/usr/bin/env python3
"""Run the dev_flow main sequence with one TraeX process per node."""

import argparse
from datetime import datetime, timezone
import fcntl
import json
import subprocess
import sys
import tempfile
from pathlib import Path


FLOW = Path(__file__).resolve().parent
ARTIFACTS = Path("artifacts/dev-flow")
STAGES = {
    "prepare": ("prepare", "installation.json"),
    "requirement_plan": ("requirement-plans", "plan.json"),
    "implement": ("implementations", "implementation.json"),
    "ci_test": ("ci-tests", "ci.json"),
    "ab_validate": ("experiments", "ab.json"),
    "cd_release": ("releases", "release.json"),
}
OPTIONAL = {"ab_validate": "ab", "cd_release": "cd"}


def read_object(path):
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"Expected a JSON object: {path}")
    return value


def result_path(workspace, node):
    return workspace / ARTIFACTS / STAGES[node][0] / "result.json"


def passed_result(workspace, node):
    path = result_path(workspace, node)
    try:
        result = read_object(path)
        if result.get("conclusion") != "succeeded":
            raise ValueError(f"{result.get('conclusion', 'missing conclusion')}: {result.get('reason', '')}")
    except (OSError, ValueError) as exc:
        raise TurnFailed(f"{node}: result.json has not passed: {path}: {exc}") from exc
    return result


def requested_stages(workspace):
    result = passed_result(workspace, "requirement_plan")
    requested = set()
    for node, section in OPTIONAL.items():
        flag = f"{section}_required"
        value = result.get(flag)
        if type(value) is not bool:
            raise TurnFailed(f"requirement_plan: result.json must contain boolean {flag}")
        if value:
            requested.add(node)
    return requested


def check_prerequisites(node, workspace, requested):
    for previous in STAGES:
        if previous == node:
            break
        if previous not in OPTIONAL or previous in requested:
            passed_result(workspace, previous)


def make_prompt(node, workspace, task):
    contract = FLOW / "contracts" / node
    prompts = contract / "prompts"
    stage_dir = ARTIFACTS / STAGES[node][0]
    minimal = {"conclusion": "succeeded"}
    if node == "requirement_plan":
        minimal.update(ab_required=False, cd_required=False)
    parts = [
        f"""你是固定串行 dev_flow 的当前阶段执行者，只执行 dev_flow/{node}。不要运行其他 Node，也不要另做路由。
项目根目录：{workspace}
本阶段定义目录：{contract}

【必须落盘：后续阶段的唯一执行门禁】
固定结果文件：{result_path(workspace, node)}
本阶段实际完成并核验通过后，必须把最小结果写入这个固定 result.json：
{json.dumps(minimal, ensure_ascii=False)}
只在最终回复里说“完成”、只写其他文件或只打印 JSON 都不算。没有写入固定文件，或 conclusion 不是 succeeded，后续阶段不会执行。
运行器已把本轮结果置为 running；即使复用已有业务成果，也必须重新确认并写入当前结果，不能沿用旧的成功标记。
失败或前置缺失时写相应 conclusion，可附 reason；正常 queued/running 继续等待，不能提前写 succeeded。
最小结果格式见 {contract / 'output.schema.json'}。执行器只读取固定结果的 conclusion 和规划节点的 AB/CD 决定，不校验业务报告引用、gate.json、快照或完整业务字段。
详细业务信息继续保存到 {stage_dir / STAGES[node][1]} 和本阶段记录目录，供后续 Agent 与评测复核；不要为了发布最小结果省略实际业务工作或原始证据。
下文涉及 gate、工件、快照、报告和失效记录的要求由 Agent 执行并保存到业务产物，不是 result.json 的必填字段。
参数或问题先自行查证；本阶段内处理可恢复失败。确实不能推进时落失败记录，不停下来询问用户。不要修改编排器、Node 定义或平台运行配置。""",
        "本次用户任务（按原始文本或文件内容传入）：\n" + task,
    ]
    if node == "requirement_plan":
        parts.append(
            "【必填调度决定】在固定 requirement-plans/result.json 顶层写布尔 ab_required 和 cd_required。"
            "上面的 false 仅是格式示例；必须按当前有效需求填写，要求执行就写 true，未要求或已撤销写 false。"
            "缺少、字符串或数字都不能作为调度决定，后续阶段不会执行。"
            "业务计划仍保存到 plan.json，但执行器不从 plan.json、TODO 或最终回复推断 AB/CD。"
        )
    resources = [prompts / "main.md", *sorted(p for p in prompts.glob("*.md") if p.name != "main.md")]
    if node in ("implement", "ci_test", *OPTIONAL):
        resources.append(FLOW / "shared/worktree_snapshot.md")
    if node in ("ci_test", *OPTIONAL):
        resources.append(FLOW / "shared/cli_tasks.md")
    for path in resources:
        parts.append(f"## {path.relative_to(FLOW)}\n\n{path.read_text(encoding='utf-8')}")
    return "\n\n".join(parts) + "\n"


class TurnFailed(RuntimeError):
    """An executed TRAE turn reached a terminal result but did not pass."""


def write_terminal(run_dir, status):
    target = run_dir / 'turn-result.json'
    temp = target.with_suffix('.tmp')
    temp.write_text(json.dumps({'schema_version': 'code_flow.turn.v1', 'status': status,
                                'ended_at': datetime.now(timezone.utc).isoformat()}) + '\n', encoding='utf-8')
    temp.replace(target)


def run_traex(trace, workspace, prompt, lock):
    trace.mkdir()
    with (trace / "events.jsonl").open("w") as events, (trace / "stderr.log").open("w") as stderr:
        proc = subprocess.run(
            ["traex", "exec", "--json", "--sandbox", "workspace-write",
             "--dangerously-bypass-approvals-and-sandbox", "--skip-git-repo-check",
             "-C", str(workspace), "-o", str(trace / "final.md"), "-"],
            cwd=workspace, input=prompt, encoding="utf-8", stdout=events, stderr=stderr,
            check=False, pass_fds=(lock.fileno(),),
        )
    terminal = None
    with (trace / 'events.jsonl').open(encoding='utf-8', errors='replace') as stream:
        for line in stream:
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if isinstance(event, dict) and event.get('type') in {'turn.completed', 'turn.failed'}:
                terminal = event['type']
    if terminal is None or proc.returncode < 0:
        raise RuntimeError(f'TRAE did not reach a terminal turn (exit {proc.returncode}); see {trace}')
    if terminal == 'turn.failed' or proc.returncode != 0:
        raise TurnFailed(f'TRAE turn failed (exit {proc.returncode}); see {trace}')


def run_node(node, workspace, task, run_dir, lock, requested):
    check_prerequisites(node, workspace, requested)
    path = result_path(workspace, node)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Each invocation must publish its own result, including verified reuse.
    path.write_text(json.dumps({"conclusion": "running"}) + "\n", encoding="utf-8")
    trace = run_dir / node
    print(f"[start] {node}", flush=True)
    run_traex(trace, workspace, make_prompt(node, workspace, task), lock)
    passed_result(workspace, node)
    print(f"[done]  {node}: {path.relative_to(workspace)}", flush=True)


def bootstrap_skills(workspace):
    agents = ("codex", "traex")

    def skill_command(action, selected):
        try:
            proc = subprocess.run(
                ["dev_sim", "skill", action, "--agent", ",".join(selected),
                 "--project-root", str(workspace), "--json"],
                cwd=workspace, capture_output=True, encoding="utf-8", check=False,
            )
        except FileNotFoundError as exc:
            raise RuntimeError("host preflight: install dev_sim on PATH before starting code-flow") from exc
        if proc.returncode != 0:
            detail = proc.stderr.strip() or proc.stdout.strip()
            raise RuntimeError(f"host preflight: dev_sim skill {action} exited {proc.returncode}: {detail}")
        return proc.stdout

    def states():
        report = json.loads(skill_command("status", agents))
        rows = report.get("installations") if isinstance(report, dict) else None
        if not isinstance(rows, list):
            raise RuntimeError("host preflight: dev_sim skill status did not return installations")
        result = {row.get("agent"): row.get("state") for row in rows if isinstance(row, dict)}
        for agent in agents:
            if result.get(agent) not in ("missing", "current", "outdated", "modified"):
                raise RuntimeError(f"host preflight: unknown dev-sim skill state for {agent}: {result.get(agent)}")
        return result

    current = states()
    missing = [agent for agent in agents if current[agent] == "missing"]
    if missing:
        print(f"[bootstrap] Installing missing dev-sim skills: {', '.join(missing)}", flush=True)
        skill_command("install", missing)
        verified = states()
        for agent in missing:
            if verified[agent] != "current":
                raise RuntimeError(f"host preflight: dev-sim skill for {agent} was not installed correctly")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", required=True, type=Path, help="directory for every node and its artifacts")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--task", help="task text")
    source.add_argument("--task-file", type=Path, help="UTF-8 task file, or - for stdin")
    args = parser.parse_args()
    workspace = args.workspace.expanduser().resolve()
    if not workspace.is_dir():
        parser.error(f"workspace is not a directory: {workspace}")
    run_dir = None
    try:
        if args.task is not None:
            task = args.task
        elif str(args.task_file) == '-':
            task = sys.stdin.read()
        else:
            task = args.task_file.read_text(encoding='utf-8')
        if not task.strip():
            parser.error("task must not be empty")
        logs = workspace / ARTIFACTS / "code-flow"
        logs.mkdir(parents=True, exist_ok=True)
        with (logs / ".lock").open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise RuntimeError(f"another code-flow run holds the workspace lock: {workspace}") from None
            bootstrap_skills(workspace)
            run_dir = Path(tempfile.mkdtemp(prefix="run-", dir=logs))
            print(f"Logs: {run_dir}", flush=True)
            requested = set()
            for node in STAGES:
                if node in OPTIONAL and node not in requested:
                    print(f"[skip]  {node}: not requested", flush=True)
                    continue
                run_node(node, workspace, task, run_dir, lock, requested)
                if node == "requirement_plan":
                    requested = requested_stages(workspace)
            write_terminal(run_dir, 'success')
    except TurnFailed as exc:
        print(f"[failed] {exc}", file=sys.stderr)
        if run_dir is not None:
            write_terminal(run_dir, 'failed')
        return 1
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"[failed] {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
