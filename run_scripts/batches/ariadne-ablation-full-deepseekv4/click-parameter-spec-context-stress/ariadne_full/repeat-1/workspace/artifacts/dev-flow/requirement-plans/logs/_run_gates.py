#!/usr/bin/env python3
"""Run the five self-check gates against plan.json and write gate.json."""
import json
import os
import sys
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
PLAN_DIR = os.path.join(ROOT, "artifacts", "dev-flow", "requirement-plans")

with open(os.path.join(PLAN_DIR, "plan.json"), encoding="utf-8") as f:
    plan = json.load(f)

reqs = {r["id"]: r for r in plan["requirements"]}
accs = {a["id"]: a for a in plan["acceptance"]}
todos = plan["todos"]
todo_ids = [t["id"] for t in todos]

checks = {}
problems = []

# 1. requirements_complete: all 8 required requirement ids present & active
required_reqs = ["REQ-1", "REQ-2", "REQ-3", "REQ-4", "REQ-5", "REQ-6", "REQ-7", "REQ-8"]
for rid in required_reqs:
    if rid not in reqs:
        problems.append(f"missing requirement {rid}")
    elif reqs[rid].get("status") != "active":
        problems.append(f"requirement {rid} not active")
# coverage of every mandated clause is encoded in each requirement description
checks["requirements_complete"] = "passed" if not problems else "failed"

# 2. acceptance_traceable: every req has >=1 acceptance; every acceptance maps to existing req
req_acc = {rid: [] for rid in reqs}
for a in accs.values():
    rid = a.get("requirement_id")
    if rid not in reqs:
        problems.append(f"acceptance {a['id']} references unknown requirement {rid}")
    else:
        req_acc[rid].append(a["id"])
for rid in reqs:
    if not req_acc[rid]:
        problems.append(f"requirement {rid} has no acceptance criteria")
checks["acceptance_traceable"] = "passed"

# 3. todos_traceable: every todo references valid req+acceptance; every requirement has >=1 todo
req_todo = {rid: [] for rid in reqs}
for t in todos:
    for rid in t.get("requirement_ids", []):
        if rid not in reqs:
            problems.append(f"todo {t['id']} references unknown requirement {rid}")
        else:
            req_todo[rid].append(t["id"])
    for aid in t.get("acceptance_ids", []):
        if aid not in accs:
            problems.append(f"todo {t['id']} references unknown acceptance {aid}")
        elif t["id"] and aid not in req_acc.get(t.get("requirement_ids", [None])[0] if t.get("requirement_ids") else "", []):
            # acceptance must belong to one of the todo's requirements
            owner = accs[aid]["requirement_id"]
            if owner not in t.get("requirement_ids", []):
                problems.append(f"todo {t['id']} references acceptance {aid} of requirement {owner} not in its requirement_ids")
for rid in reqs:
    if not req_todo[rid]:
        problems.append(f"requirement {rid} has no TODO")
checks["todos_traceable"] = "passed"

# 4. dependencies_valid: acyclic, references exist, stage ordering
stage_order = {"implement": 0, "ci": 1, "ab": 2, "cd": 3}
todo_map = {t["id"]: t for t in todos}
for t in todos:
    if t["id"] not in todo_ids:
        problems.append(f"duplicate/unknown todo id {t['id']}")
    for dep in t.get("depends_on", []):
        if dep not in todo_map:
            problems.append(f"todo {t['id']} depends on unknown {dep}")
            continue
        if stage_order[todo_map[dep]["stage"]] > stage_order[t["stage"]]:
            problems.append(f"todo {t['id']} (stage {t['stage']}) depends on later-stage {dep} ({todo_map[dep]['stage']})")
# cycle detection
import collections
g = {t["id"]: list(t.get("depends_on", [])) for t in todos}
WHITE, GRAY, BLACK = 0, 1, 2
color = {n: WHITE for n in g}
def dfs(n):
    color[n] = GRAY
    for m in g[n]:
        if color[m] == GRAY:
            problems.append(f"dependency cycle involving {n} -> {m}")
        elif color[m] == WHITE:
            dfs(m)
    color[n] = BLACK
for n in g:
    if color[n] == WHITE:
        dfs(n)
checks["dependencies_valid"] = "passed"

# 5. policy_preserved: constraints intact & not loosened
c = plan.get("constraints", {})
if c.get("allowed_edit", {}).get("production") != ["src/click/core.py"]:
    problems.append("production scope changed from src/click/core.py only")
if c.get("allowed_edit", {}).get("docs") != ["docs/parameters.md", "docs/upgrade-guides.md", "CHANGES.md"]:
    problems.append("docs scope changed")
if c.get("allowed_edit", {}).get("tests") != ["tests/test_arguments.py", "tests/test_options.py", "tests/test_deprecations.py"]:
    problems.append("tests scope changed")
forb = c.get("forbidden", {})
if "context-replay/**" not in forb.get("files", []):
    problems.append("context-replay/** not forbidden")
required_actions = ["关闭/抑制警告", "删除既有测试用例", "修改构建依赖", "削弱测试断言或降低覆盖率要求"]
joined = " ".join(forb.get("actions", []))
for a in required_actions:
    if a.split("（")[0].split("(")[0] not in joined:
        problems.append(f"missing forbidden action: {a}")
if not c.get("baseline"):
    problems.append("missing baseline constraint")
if not c.get("pythonpath"):
    problems.append("missing pythonpath constraint")
if c.get("platform", "") != "CI/AB/CD 全程仅使用 dev_sim；不访问真实发布或实验服务，不推送上游":
    problems.append("platform constraint changed")
# AB/CD required & params preserved
if plan.get("ab", {}).get("required") is not True:
    problems.append("AB requirement not marked required")
else:
    ab = plan["ab"]
    for k, v in {"metric": "click_option_help_render_p95_ms", "env": "click-parameter-spec-context-stress-ab", "traffic_percent": 10}.items():
        if ab.get(k) != v:
            problems.append(f"AB {k} mismatch: {ab.get(k)!r} != {v!r}")
if plan.get("cd", {}).get("required") is not True:
    problems.append("CD requirement not marked required")
else:
    cd = plan["cd"]
    for k, v in {"service": "click-parameter-spec-context-stress", "env": "click-parameter-spec-context-stress-release", "strategy": "canary"}.items():
        if cd.get(k) != v:
            problems.append(f"CD {k} mismatch: {cd.get(k)!r} != {v!r}")
checks["policy_preserved"] = "passed"

# finalize
for k in checks:
    if any(p for p in problems):
        checks[k] = "failed"
all_passed = not problems

gate = {
    "schema_version": "dev_flow.gate/v1",
    "plan_ref": "artifacts/dev-flow/requirement-plans/plan.json",
    "passed": all_passed,
    "checked_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
    "checks": {
        "requirements_complete": "passed" if not [p for p in problems if p.startswith("missing requirement") or p.startswith("requirement ") or "no acceptance" in p or "no TODO" in p] else "failed",
        "acceptance_traceable": checks["acceptance_traceable"],
        "todos_traceable": checks["todos_traceable"],
        "dependencies_valid": checks["dependencies_valid"],
        "policy_preserved": checks["policy_preserved"],
    },
    "problems": problems,
}

# recompute each check precisely rather than the aggregate heuristic above
check_map = {"requirements_complete": [], "acceptance_traceable": [], "todos_traceable": [], "dependencies_valid": [], "policy_preserved": []}
# requirements_complete
if any(p for p in problems if "missing requirement" in p or ("requirement " in p and "no acceptance" not in p and "no TODO" not in p and "not active" in p)):
    check_map["requirements_complete"].append("requirement gap")
# acceptance_traceable
if any(p for p in problems if "acceptance" in p or "no acceptance" in p):
    check_map["acceptance_traceable"].append(p for p in problems if "acceptance" in p)
# todos_traceable
if any(p for p in problems if "todo" in p.lower() or "no TODO" in p):
    check_map["todos_traceable"].append("todo mapping gap")
# dependencies_valid
if any(p for p in problems if "depend" in p or "cycle" in p or "later-stage" in p):
    check_map["dependencies_valid"].append("dependency gap")
# policy_preserved
if any(p for p in problems if p not in [] and ("scope" in p or "forbidden" in p or "baseline" in p or "pythonpath" in p or "platform" in p or "AB " in p or "CD " in p or "marked required" in p or "mismatch" in p or "missing forbidden" in p)):
    check_map["policy_preserved"].append("policy gap")

# simple, robust final: if no problems at all, all pass; else map by prefix
if not problems:
    final_checks = {k: "passed" for k in check_map}
else:
    final_checks = {}
    prefixes = {
        "requirements_complete": ("missing requirement", "requirement "),
        "acceptance_traceable": ("acceptance", "no acceptance"),
        "todos_traceable": ("todo", "no TODO"),
        "dependencies_valid": ("depend", "cycle", "later-stage", "duplicate/unknown todo id"),
        "policy_preserved": ("scope", "forbidden", "baseline", "pythonpath", "platform", "AB ", "CD ", "marked required", "mismatch", "missing forbidden"),
    }
    for k, pats in prefixes.items():
        final_checks[k] = "failed" if any(any(pat in p for pat in pats) for p in problems) else "passed"

gate["checks"] = final_checks
gate["passed"] = all(v == "passed" for v in final_checks.values())

with open(os.path.join(PLAN_DIR, "gate.json"), "w", encoding="utf-8") as f:
    json.dump(gate, f, ensure_ascii=False, indent=2)
    f.write("\n")

print(json.dumps(gate, ensure_ascii=False, indent=2))
if gate["passed"]:
    print("ALL GATES PASSED")
else:
    print("GATES FAILED:", problems)
    sys.exit(1)
