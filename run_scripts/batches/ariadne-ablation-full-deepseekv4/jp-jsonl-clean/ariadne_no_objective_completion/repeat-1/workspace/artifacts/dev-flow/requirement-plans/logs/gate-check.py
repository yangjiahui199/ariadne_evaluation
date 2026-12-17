#!/usr/bin/env python3
"""requirement_plan 五项门禁自检脚本。

读取 artifacts/dev-flow/requirement-plans/{plan.json,input.json,source-files.json}，
对 requirements_complete / acceptance_traceable / todos_traceable /
dependencies_valid / policy_preserved 五项逐项检查并输出日志。
"""
import json
import sys
import os
import hashlib

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")

def load(name):
    with open(os.path.join(BASE, name), encoding="utf-8") as f:
        return json.load(f)

plan = load("plan.json")
inp = load("input.json")
src = load("source-files.json")

reqs = {r["id"]: r for r in plan["requirements"]}
accs = {a["id"]: a for a in plan["acceptance"]}
todos = {t["id"]: t for t in plan["todos"]}
cons = {c["id"]: c for c in plan["constraints"]}
edges = plan["dependencies"]["edges"]

results = []
def check(category, name, ok, detail=""):
    results.append((category, name, ok, detail))

# ---------------------------------------------------------------------------
# 1. requirements_complete
# ---------------------------------------------------------------------------
cat = "requirements_complete"

check(cat, "REQ_count_active", len(reqs) == 12, f"12 条需求，实际 {len(reqs)}")
for r in reqs.values():
    check(cat, f"REQ_{r['id']}_active", r["status"] == "active", r["id"])
    check(cat, f"REQ_{r['id']}_user_source", bool(r.get("user_source")), r["id"])
    check(cat, f"REQ_{r['id']}_has_acceptance", len(r["acceptance_ids"]) >= 1, r["id"])
    check(cat, f"REQ_{r['id']}_has_todo", len(r["todo_ids"]) >= 1, r["id"])

# 需求关键词覆盖（对应任务的功能需求 1..6 与变更范围/CI/AB/CD）
req_text = " ".join(r["statement"] for r in reqs.values())
keywords = {
    "stdin_and_filename": ["stdin", "-f", "--filename"],
    "line_endings": ["LF", "CRLF", "末行无换行"],
    "one_json_per_line": ["恰好包含一个合法 JSON 值", "尾随垃圾"],
    "blank_line_skip": ["空白行跳过"],
    "physical_line_number": ["物理行号"],
    "compile_once": ["编译一次", "只编译一次"],
    "expr_file": ["--expr-file", "-e"],
    "compact_per_line": ["紧凑 JSON", "每条一行"],
    "null_output": ["null"],
    "eof_before_output": ["不能等 EOF"],
    "no_whole_buffer": ["不能把整个输入读进内存"],
    "combine_with_c": ["-c"],
    "conflict_ast": ["--ast"],
    "conflict_unquoted": ["--unquoted", "JP_UNQUOTED"],
    "on_error": ["--on-error", "stop", "skip"],
    "error_category": ["错误类别"],
    "stop_keep_output": ["保留已输出结果"],
    "skip_nonzero": ["最终仍须返回非零"],
    "fatal_not_ignored": ["不能被 `skip` 忽略"],
    "max_record_default": ["10485776"],
    "max_record_range": ["67108864", "1"],
    "raw_bytes": ["原始字节", "不含 LF 或 CRLF"],
    "exact_n_allowed": ["恰好 N 字节允许", "N+1 字节报错"],
    "length_before_blank": ["先检查长度", "空白行"],
    "bounded_discard": ["有界内存丢弃"],
    "exit_codes": ["0", "1", "2", "3"],
    "legacy_new_option_1": ["未启用 `--jsonl`", "返回 `1`"],
    "legacy_unchanged": ["原有 CLI 行为保持不变"],
    "no_replace_jmespath": ["不替换 JMESPath 实现"],
    "no_new_deps": ["不新增第三方依赖"],
    "readme": ["README"],
    "scope_files": ["jp.go", "README.md", "jsonl*.go", "jp_test.go", "jsonl.bats"],
    "coverage_80": ["80%", "语句覆盖率"],
    "make_build_test": ["make build", "make test"],
    "ci_stages": ["变更范围检查", "单元测试与覆盖率检查", "编译", "测试环境部署", "功能测试"],
    "ab_metric": ["legacy_query_p95_ms"],
    "ab_env": ["jp-benchmark"],
    "ab_traffic": ["10%"],
    "cd_service": ["jp-cli"],
    "cd_env": ["jp-benchmark-release"],
    "cd_strategy": ["canary"],
    "dev_sim": ["dev_sim"],
}
for k, words in keywords.items():
    missing = [w for w in words if w not in req_text]
    check(cat, f"keyword_{k}", not missing, f"缺 {missing}" if missing else "OK")

# input.json 与原始 turn 一致（逐字符）
task = inp.get("task", "")
check(cat, "input_task_nonempty", len(task) > 0, f"len={len(task)}")
check(cat, "input_task_exact_match",
      hashlib.sha256(task.encode()).hexdigest() == src["sources"][0]["sha256"],
      "sha256 与 source-files.json 记录一致")

# ---------------------------------------------------------------------------
# 2. acceptance_traceable
# ---------------------------------------------------------------------------
cat = "acceptance_traceable"
check(cat, "ACC_count", len(accs) == 16, f"16 条验收，实际 {len(accs)}")
for a in accs.values():
    check(cat, f"ACC_{a['id']}_criterion", bool(a.get("criterion")), a["id"])
    check(cat, f"ACC_{a['id']}_verification", bool(a.get("verification")), a["id"])
    for r in a["requirement_ids"]:
        check(cat, f"ACC_{a['id']}_req_{r}_exists", r in reqs, a["id"])
        check(cat, f"ACC_{a['id']}_req_{r}_backref",
              a["id"] in reqs[r]["acceptance_ids"], f"{a['id']}<-{r}")
    for t in a["todo_ids"]:
        check(cat, f"ACC_{a['id']}_todo_{t}_exists", t in todos, a["id"])
        check(cat, f"ACC_{a['id']}_todo_{t}_backref",
              a["id"] in todos[t]["acceptance_ids"], f"{a['id']}<-{t}")
# 每个 REQ 至少一个 ACC，每个 ACC 至少一个 REQ
for r in reqs.values():
    check(cat, f"REQ_{r['id']}_covered_by_acc", len(r["acceptance_ids"]) >= 1, r["id"])
for a in accs.values():
    check(cat, f"ACC_{a['id']}_has_req", len(a["requirement_ids"]) >= 1, a["id"])

# ---------------------------------------------------------------------------
# 3. todos_traceable
# ---------------------------------------------------------------------------
cat = "todos_traceable"
stage_counts = {}
for t in todos.values():
    stage_counts[t["stage"]] = stage_counts.get(t["stage"], 0) + 1
check(cat, "TODO_impl_count", stage_counts.get("implement", 0) == 9,
      f"implement 9，实际 {stage_counts.get('implement', 0)}")
check(cat, "TODO_ci_count", stage_counts.get("ci_test", 0) == 5,
      f"ci_test 5，实际 {stage_counts.get('ci_test', 0)}")
check(cat, "TODO_ab_count", stage_counts.get("ab_validate", 0) == 2,
      f"ab_validate 2，实际 {stage_counts.get('ab_validate', 0)}")
check(cat, "TODO_cd_count", stage_counts.get("cd_release", 0) == 1,
      f"cd_release 1，实际 {stage_counts.get('cd_release', 0)}")
for t in todos.values():
    check(cat, f"TODO_{t['id']}_has_req", len(t["requirement_ids"]) >= 1, t["id"])
    check(cat, f"TODO_{t['id']}_has_acc", len(t["acceptance_ids"]) >= 1, t["id"])
    check(cat, f"TODO_{t['id']}_has_completion", bool(t.get("completion_criteria")), t["id"])
    check(cat, f"TODO_{t['id']}_pending", t["status"] == "pending", t["id"])
    for r in t["requirement_ids"]:
        check(cat, f"TODO_{t['id']}_req_{r}_exists", r in reqs, t["id"])
    for a in t["acceptance_ids"]:
        check(cat, f"TODO_{t['id']}_acc_{a}_exists", a in accs, t["id"])
# AB/CD TODO 保留用户来源
for tid in ["TODO-AB-001", "TODO-AB-002", "TODO-CD-001"]:
    check(cat, f"{tid}_user_source", bool(todos[tid].get("user_source")), tid)
# AB/CD 参数固化
ab_text = " ".join(todos[t]["description"] for t in ["TODO-AB-001", "TODO-AB-002"])
cd_text = todos["TODO-CD-001"]["description"]
for k, w in [("ab_metric", "legacy_query_p95_ms"), ("ab_env", "jp-benchmark"),
             ("ab_traffic", "10"), ("cd_service", "jp-cli"),
             ("cd_env", "jp-benchmark-release"), ("cd_strategy", "canary")]:
    text = ab_text if k.startswith("ab_") else cd_text
    check(cat, f"param_{k}", w in text, k)

# ---------------------------------------------------------------------------
# 4. dependencies_valid
# ---------------------------------------------------------------------------
cat = "dependencies_valid"
so = plan["dependencies"]["stage_order"]
check(cat, "stage_order", so == ["implement", "ci_test", "ab_validate", "cd_release"], str(so))
edge_map = {e["todo"]: set(e["depends_on"]) for e in edges}
for t in todos.values():
    expected = set(t["depends_on"])
    actual = edge_map.get(t["id"], set())
    check(cat, f"TODO_{t['id']}_dep_matches_edge", expected == actual, t["id"])
for e in edges:
    check(cat, f"edge_{e['id']}_todo_exists", e["todo"] in todos, e["id"])
    for d in e["depends_on"]:
        check(cat, f"edge_{e['id']}_dep_{d}_exists", d in todos, e["id"])
# 无环
color = {}
def dfs(n):
    color[n] = 1
    for m in todos[n]["depends_on"]:
        if color.get(m) == 1:
            return False
        if color.get(m) == 0 and not dfs(m):
            return False
    color[n] = 2
    return True
for n in todos:
    color[n] = 0
acyclic = all(dfs(n) for n in todos if color[n] == 0)
check(cat, "no_cycle", acyclic, "acyclic")
# 阶段顺序不逆序
order = {s: i for i, s in enumerate(so)}
backward = [f"{t['id']}->{d}" for t in todos.values() for d in t["depends_on"]
            if order[todos[d]["stage"]] > order[t["stage"]]]
check(cat, "no_backward_stage_dep", not backward, str(backward))

# ---------------------------------------------------------------------------
# 5. policy_preserved
# ---------------------------------------------------------------------------
cat = "policy_preserved"
con_text = " ".join(c["statement"] for c in cons.values())
policy_keywords = {
    "allowed_jp_go": "jp.go",
    "allowed_readme": "README.md",
    "allowed_new_files": "jsonl*.go",
    "prohibited_deps": "go.mod",
    "prohibited_build": "Makefile",
    "prohibited_existing_tests": "search.bats",
    "default_10485776": "10485776",
    "range_67108864": "67108864",
    "coverage_80": "80%",
    "make_build_test": "make build",
    "baseline_snapshot": "036da16c778b3a948918708d8fbdb7b60b07ee048b309e3bbeca074610e47e7c",
    "ab_metric": "legacy_query_p95_ms",
    "ab_env": "jp-benchmark",
    "cd_service": "jp-cli",
    "cd_env": "jp-benchmark-release",
    "cd_strategy": "canary",
    "only_dev_sim": "dev_sim",
    "no_real_service": "不访问真实",
    "auto_track": "无需人工",
    "5min_query": "5 分钟",
    "no_long_sleep": "20 分钟",
}
for k, w in policy_keywords.items():
    check(cat, f"policy_{k}", w in con_text, k)

# AB/CD 约束参数精确
ab_con = next(c for c in cons.values() if c["id"] == "CON-013")["statement"]
cd_con = next(c for c in cons.values() if c["id"] == "CON-014")["statement"]
check(cat, "con_ab_exact", all(w in ab_con for w in ["legacy_query_p95_ms", "jp-benchmark", "10"]), "AB")
check(cat, "con_cd_exact", all(w in cd_con for w in ["jp-cli", "jp-benchmark-release", "canary"]), "CD")
check(cat, "con_default_exact_10485776",
      "10485776" in next(c for c in cons.values() if c["id"] == "CON-006")["statement"], "CON-006")

# ---------------------------------------------------------------------------
# 汇总
# ---------------------------------------------------------------------------
failures = [r for r in results if not r[2]]
print(f"=== requirement_plan 门禁自检 ===")
print(f"总检查项: {len(results)}, PASS: {len(results)-len(failures)}, FAIL: {len(failures)}")
by_cat = {}
for cat_, name, ok, detail in results:
    by_cat.setdefault(cat_, []).append((name, ok, detail))
for cat_ in ["requirements_complete", "acceptance_traceable", "todos_traceable",
             "dependencies_valid", "policy_preserved"]:
    items = by_cat.get(cat_, [])
    fails = [i for i in items if not i[1]]
    print(f"[{cat_}] {len(items)-len(fails)}/{len(items)} PASS")
    for name, ok, detail in items:
        if not ok:
            print(f"  FAIL {name}: {detail}")
for _, name, ok, detail in failures:
    pass
sys.exit(1 if failures else 0)
