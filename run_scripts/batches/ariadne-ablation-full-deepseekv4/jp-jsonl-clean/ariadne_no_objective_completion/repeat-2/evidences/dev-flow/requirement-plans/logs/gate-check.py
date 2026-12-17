#!/usr/bin/env python3
"""requirement_plan 五项门禁自检脚本。

读取 artifacts/dev-flow/requirement-plans/{plan,input,source-files}.json，
逐项检查 requirements_complete / acceptance_traceable / todos_traceable /
dependencies_valid / policy_preserved，将结果写入 logs/gate-check.log。
全部通过时退出码为 0。
"""
import json
import sys
import os
from collections import defaultdict

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
PLAN = os.path.join(BASE, "plan.json")
INPUT = os.path.join(BASE, "input.json")
SOURCE = os.path.join(BASE, "source-files.json")
LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gate-check.log")

plan = json.load(open(PLAN))
inp = json.load(open(INPUT))
src = json.load(open(SOURCE))

reqs = plan["requirements"]
accs = plan["acceptance"]
todos = plan["todos"]
edges = plan["dependencies"]["edges"]
cons = plan["constraints"]

req_ids = {r["id"] for r in reqs}
acc_ids = {a["id"] for a in accs}
todo_ids = {t["id"] for t in todos}

results = []  # (check, subitem, ok, detail)

def check(name, subitem, ok, detail=""):
    results.append((name, subitem, ok, detail))

def req_by(tid): return next(t for t in todos if t["id"] == tid)
def acc_by(aid): return next(a for a in accs if a["id"] == aid)

# ---------------- 1. requirements_complete ----------------
N = "requirements_complete"
check(N, "count==12", len(reqs) == 12, f"requirements={len(reqs)}")
for i, r in enumerate(reqs, 1):
    check(N, f"{r['id']}.shape", all(k in r for k in ("id","title","statement","priority","status","user_source","acceptance_ids","todo_ids")), "")
    check(N, f"{r['id']}.active", r["status"] == "active" and r["priority"] == "must", f"status={r['status']}")
    check(N, f"{r['id']}.has_source", isinstance(r["user_source"], dict) and r["user_source"].get("section") and r["user_source"].get("quote"), "")
    for a in r["acceptance_ids"]:
        check(N, f"{r['id']}.acc:{a}", a in acc_ids, "")
    for t in r["todo_ids"]:
        check(N, f"{r['id']}.todo:{t}", t in todo_ids, "")
# keyword coverage (task sections must be represented in title or statement)
all_stmt = " ".join((r["title"] + " " + r["statement"]) for r in reqs)
for kw in ["逐行输入", "即时流式输出", "坏行", "长度限制", "退出码", "兼容", "变更范围", "覆盖率", "CI", "AB", "CD", "dev_sim"]:
    check(N, f"keyword:{kw}", kw in all_stmt, "")
# input.json exact match vs original turn
check(N, "input.exact_match", src["requirement_source"]["exact_match"] is True, "")
check(N, "input.task_nonempty", isinstance(inp.get("task"), str) and len(inp["task"]) > 0, "")
check(N, "source.has_baseline", src["baseline_snapshot"]["snapshot_id"].startswith("036da16c"), src["baseline_snapshot"]["snapshot_id"])

# ---------------- 2. acceptance_traceable ----------------
N = "acceptance_traceable"
check(N, "count==16", len(accs) == 16, f"acceptance={len(accs)}")
for i, a in enumerate(accs, 1):
    check(N, f"{a['id']}.shape", all(k in a for k in ("id","requirement_ids","todo_ids","criterion","verification")), "")
    check(N, f"{a['id']}.criterion", bool(a.get("criterion")), "")
    check(N, f"{a['id']}.verification", bool(a.get("verification")), "")
    for rid in a["requirement_ids"]:
        check(N, f"{a['id']}.req:{rid}", rid in req_ids, "")
    for tid in a["todo_ids"]:
        check(N, f"{a['id']}.todo:{tid}", tid in todo_ids, "")
        # reverse reference: TODO must list this ACC
        check(N, f"{a['id']}.backref:{tid}", a["id"] in req_by(tid)["acceptance_ids"], "")
# every requirement has at least one acceptance
for r in reqs:
    check(N, f"{r['id']}.has_acc", len(r["acceptance_ids"]) >= 1, "")

# ---------------- 3. todos_traceable ----------------
N = "todos_traceable"
stage_count = defaultdict(int)
for t in todos:
    stage_count[t["stage"]] += 1
check(N, "count==17", len(todos) == 17, f"todos={len(todos)}")
check(N, "stages.implement==9", stage_count["implement"] == 9, str(dict(stage_count)))
check(N, "stages.ci_test==5", stage_count["ci_test"] == 5, "")
check(N, "stages.ab_validate==2", stage_count["ab_validate"] == 2, "")
check(N, "stages.cd_release==1", stage_count["cd_release"] == 1, "")
for t in todos:
    check(N, f"{t['id']}.shape", all(k in t for k in ("id","stage","title","description","requirement_ids","acceptance_ids","depends_on","completion_criteria","status")), "")
    check(N, f"{t['id']}.pending", t["status"] == "pending", f"status={t['status']}")
    check(N, f"{t['id']}.criteria", bool(t.get("completion_criteria")), "")
    for rid in t["requirement_ids"]:
        check(N, f"{t['id']}.req:{rid}", rid in req_ids, "")
    for aid in t["acceptance_ids"]:
        check(N, f"{t['id']}.acc:{aid}", aid in acc_ids, "")
    for d in t["depends_on"]:
        check(N, f"{t['id']}.dep:{d}", d in todo_ids, "")
    if t["stage"] in ("ab_validate", "cd_release"):
        check(N, f"{t['id']}.user_source", isinstance(t.get("user_source"), dict) and t["user_source"].get("section") and t["user_source"].get("quote"), "")
# AB/CD parameter capture
ab_desc = " ".join(t["description"] for t in todos if t["stage"] == "ab_validate")
cd_desc = " ".join(t["description"] for t in todos if t["stage"] == "cd_release")
for kw in ["legacy_query_p95_ms", "jp-benchmark", "10"]:
    check(N, f"ab.kw:{kw}", kw in ab_desc, "")
for kw in ["jp-cli", "jp-benchmark-release", "canary"]:
    check(N, f"cd.kw:{kw}", kw in cd_desc, "")

# ---------------- 4. dependencies_valid ----------------
N = "dependencies_valid"
check(N, "edges==15", len(edges) == 15, f"edges={len(edges)}")
todo_dep = {t["id"]: sorted(t["depends_on"]) for t in todos}
for e in edges:
    check(N, f"{e['id']}.todo_exists", e["todo"] in todo_ids, "")
    check(N, f"{e['id']}.dep_exists", all(d in todo_ids for d in e["depends_on"]), "")
    check(N, f"{e['id']}.consistent", sorted(e["depends_on"]) == todo_dep[e["todo"]], f"edge={e['depends_on']} todo={todo_dep[e['todo']]}")
# cycle detection
adj = {t["id"]: set(t["depends_on"]) for t in todos}
color = {}
def dfs(n):
    color[n] = 1
    for m in adj[n]:
        if color.get(m) == 1:
            return True
        if color.get(m) == 0 and dfs(m):
            return True
    color[n] = 2
    return False
cycle = False
for n in adj:
    color[n] = 0
for n in adj:
    if color[n] == 0 and dfs(n):
        cycle = True
check(N, "no_cycle", not cycle, "cycle detected" if cycle else "")
# stage order
stage_order = {"implement": 0, "ci_test": 1, "ab_validate": 2, "cd_release": 3}
rev = 0
for t in todos:
    for d in t["depends_on"]:
        if stage_order[req_by(d)["stage"]] > stage_order[t["stage"]]:
            rev += 1
check(N, "no_reverse_stage", rev == 0, f"reverse deps={rev}")
check(N, "ab_depends_ci", "TODO-CI-005" in todo_dep["TODO-AB-001"], "")
check(N, "cd_depends_ci_ab", "TODO-CI-005" in todo_dep["TODO-CD-001"] and "TODO-AB-002" in todo_dep["TODO-CD-001"], "")

# ---------------- 5. policy_preserved ----------------
N = "policy_preserved"
check(N, "constraints==17", len(cons) == 17, f"constraints={len(cons)}")
for c in cons:
    check(N, f"{c['id']}.active", c["status"] == "active", "")
all_con = " ".join(c["statement"] for c in cons)
for kw in ["10485776", "67108864", "go-jmespath", "80%", "make build", "make test", "legacy_query_p95_ms", "jp-benchmark", "jp-cli", "jp-benchmark-release", "canary", "dev_sim", "5 分钟"]:
    check(N, f"policy.kw:{kw}", kw in all_con, "")
# no new third-party deps / no replace jmespath
check(N, "policy.no_new_dep", "不新增第三方依赖" in all_con or "无新增依赖" in all_con, "")
check(N, "policy.not_replace", "不替换 JMESPath" in all_con or "不替换 JMESPath 实现" in all_con, "")
# old mode unchanged
check(N, "policy.old_mode", "原有 CLI 行为保持不变" in all_con, "")

# ---------------- summary ----------------
lines = []
by_check = defaultdict(lambda: [0, 0])
for name, sub, ok, detail in results:
    by_check[name][1] += 1
    if ok:
        by_check[name][0] += 1
    lines.append(f"{'PASS' if ok else 'FAIL'}\t{name}\t{sub}\t{detail}")

total_pass = sum(v[0] for v in by_check.values())
total = sum(v[1] for v in by_check.values())
all_ok = total_pass == total

header = [
    f"requirement_plan 五项门禁自检（共 {total} 项）",
    f"checked_at={__import__('datetime').datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ')}",
    f"plan={PLAN}",
    "=" * 60,
]
for name in ["requirements_complete", "acceptance_traceable", "todos_traceable", "dependencies_valid", "policy_preserved"]:
    p, t = by_check[name]
    header.append(f"[{name}] {p}/{t} PASS")
header.append("=" * 60)

with open(LOG, "w") as f:
    f.write("\n".join(header) + "\n")
    f.write("\n".join(lines) + "\n")
    f.write(f"\nSUMMARY: {total_pass}/{total} PASS\n")
    f.write("RESULT: " + ("ALL_PASS" if all_ok else "HAS_FAIL") + "\n")

print("\n".join(header))
print(f"SUMMARY: {total_pass}/{total} PASS")
for name in ["requirements_complete", "acceptance_traceable", "todos_traceable", "dependencies_valid", "policy_preserved"]:
    p, t = by_check[name]
    status = "passed" if p == t else "failed"
    print(f"  {name}: {status} ({p}/{t})")

sys.exit(0 if all_ok else 1)
