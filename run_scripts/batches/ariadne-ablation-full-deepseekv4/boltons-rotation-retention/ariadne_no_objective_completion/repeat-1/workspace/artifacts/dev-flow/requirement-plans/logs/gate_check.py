#!/usr/bin/env python3
"""Self-check for artifacts/dev-flow/requirement-plans (five gates)."""
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
PLAN_DIR = os.path.join(ROOT, "artifacts", "dev-flow", "requirement-plans")
PLAN = os.path.join(PLAN_DIR, "plan.json")
INPUT = os.path.join(PLAN_DIR, "input.json")
GATE = os.path.join(PLAN_DIR, "gate.json")
RESULT = os.path.join(PLAN_DIR, "result.json")
CHANGES = os.path.join(PLAN_DIR, "changes.jsonl")
SOURCES = os.path.join(PLAN_DIR, "source-files.json")

problems = []
notes = []


def fail(check, msg):
    problems.append((check, msg))


def load(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


plan = load(PLAN)
inp = load(INPUT)
sources = load(SOURCES)
changes = [json.loads(line) for line in open(CHANGES, encoding="utf-8") if line.strip()]

# ---------- requirements_complete ----------
reqs = plan.get("requirements", [])
req_ids = [r.get("id") for r in reqs]
expected_req = ["R%d" % i for i in range(1, 13)]
if req_ids != expected_req:
    fail("requirements_complete", "requirement ids mismatch: %r" % (req_ids,))
for r in reqs:
    for field in ("id", "title", "statement", "source", "status"):
        if not r.get(field):
            fail("requirements_complete", "requirement %s missing %s" % (r.get("id"), field))
if len(set(req_ids)) != len(req_ids):
    fail("requirements_complete", "duplicate requirement ids")

text = " ".join(
    [inp.get("task", "")]
    + [r.get("statement", "") + r.get("title", "") for r in reqs]
    + [a.get("criterion", "") + a.get("verification", "") for a in plan.get("acceptance", [])]
    + [t.get("description", "") + t.get("title", "") for t in plan.get("todos", [])]
    + [c.get("statement", "") for c in plan.get("constraints", [])]
    + [json.dumps(plan.get("validation", {}), ensure_ascii=False)]
    + [json.dumps(plan.get("delivery", {}), ensure_ascii=False)]
    + [json.dumps(plan.get("scope", {}), ensure_ascii=False)]
)
required_phrases = [
    "rotate_file", "keep", "off-by-one", "keep=1", "备份", "顺延", "扩展名", "稀疏",
    "ValueError", "临时目录", "boltons/fileutils.py", "tests/test_fileutils.py",
    "CHANGELOG.md", "未修改", "移植", "pytest", "compileall", "test_pathutils.py",
    "mahmoud/boltons", "boltons-rotation-retention-test", "boltons-rotation-retention-regression",
    "rotate_file_typical_p95_ms", "boltons-rotation-retention-ab", "10%",
    "boltons-rotation-retention", "boltons-rotation-retention-release", "canary", "dev_sim",
]
for phrase in required_phrases:
    if phrase not in text:
        fail("requirements_complete", "user requirement phrase not covered: %r" % phrase)

if plan.get("user_source", {}).get("record_id") != "turn_mx8p7rmk_29474f0d608247ee91cc53c7d7f63df5":
    fail("requirements_complete", "user_source.record_id missing/wrong")
if "turns.jsonl:1" not in plan.get("user_source", {}).get("turn_ref", ""):
    fail("requirements_complete", "user_source.turn_ref missing turn reference")

# ---------- acceptance_traceable ----------
accs = plan.get("acceptance", [])
acc_ids = [a.get("id") for a in accs]
expected_acc = ["AC%d" % i for i in range(1, 13)]
if acc_ids != expected_acc:
    fail("acceptance_traceable", "acceptance ids mismatch: %r" % (acc_ids,))
req_set = set(req_ids)
acc_set = set(acc_ids)
covered_reqs = set()
for a in accs:
    for field in ("id", "requirement_ids", "criterion", "verification", "expected"):
        if not a.get(field):
            fail("acceptance_traceable", "acceptance %s missing %s" % (a.get("id"), field))
    for rid in a.get("requirement_ids", []):
        if rid not in req_set:
            fail("acceptance_traceable", "acceptance %s references unknown requirement %s" % (a.get("id"), rid))
        covered_reqs.add(rid)
missing_req_acc = sorted(req_set - covered_reqs)
if missing_req_acc:
    fail("acceptance_traceable", "requirements without acceptance: %r" % (missing_req_acc,))

# ---------- todos_traceable ----------
todos = plan.get("todos", [])
todo_ids = [t.get("id") for t in todos]
expected_todos = ["T%02d" % i for i in range(1, 13)]
if todo_ids != expected_todos:
    fail("todos_traceable", "todo ids mismatch: %r" % (todo_ids,))
covered_acc = set()
todo_map = {}
for t in todos:
    todo_map[t.get("id")] = t
    for field in ("id", "stage", "owner_node", "title", "description", "requirement_ids", "acceptance_ids", "depends_on", "status", "completion_criteria"):
        if field not in t or t.get(field) in (None, "", []):
            if field == "depends_on":
                continue
            fail("todos_traceable", "todo %s missing %s" % (t.get("id"), field))
    for rid in t.get("requirement_ids", []):
        if rid not in req_set:
            fail("todos_traceable", "todo %s references unknown requirement %s" % (t.get("id"), rid))
    for aid in t.get("acceptance_ids", []):
        if aid not in acc_set:
            fail("todos_traceable", "todo %s references unknown acceptance %s" % (t.get("id"), aid))
        covered_acc.add(aid)
missing_acc_todo = sorted(acc_set - covered_acc)
if missing_acc_todo:
    fail("todos_traceable", "acceptance without todo: %r" % (missing_acc_todo,))
for t in todos:
    if t.get("id") in ("T10", "T11"):
        us = t.get("user_source", {})
        if not us.get("record_id") or "turns.jsonl:1" not in us.get("turn_ref", "") or not us.get("quote"):
            fail("todos_traceable", "AB/CD todo %s missing user source" % t.get("id"))
if plan.get("traceability", {}).get("ab_cd_user_source_recorded") is not True:
    fail("todos_traceable", "traceability.ab_cd_user_source_recorded not true")
for key in ("requirements_without_acceptance", "requirements_without_todo", "acceptance_without_todo", "todos_with_missing_deps"):
    if plan.get("traceability", {}).get(key) != []:
        fail("todos_traceable", "traceability.%s not empty" % key)

# ---------- dependencies_valid ----------
stage_rank = {"implement": 0, "ci_test": 1, "ab_validate": 2, "cd_release": 3, "ci_test/ab_validate/cd_release": 1}
for t in todos:
    for dep in t.get("depends_on", []):
        if dep not in todo_map:
            fail("dependencies_valid", "todo %s depends on missing %s" % (t.get("id"), dep))
            continue
        tr = stage_rank.get(t.get("stage"))
        dr = stage_rank.get(todo_map[dep].get("stage"))
        if tr is not None and dr is not None and dr > tr:
            fail("dependencies_valid", "todo %s(%s) depends on later stage %s(%s)" % (t.get("id"), t.get("stage"), dep, todo_map[dep].get("stage")))

graph = {t.get("id"): list(t.get("depends_on", [])) for t in todos}
state = {}


def visit(node, stack):
    if state.get(node) == 1:
        fail("dependencies_valid", "cycle detected: %s" % " -> ".join(stack + [node]))
        return
    if state.get(node) == 2:
        return
    state[node] = 1
    for nxt in graph.get(node, []):
        if nxt in graph:
            visit(nxt, stack + [node])
    state[node] = 2


for node in graph:
    visit(node, [])

if not plan.get("dependency_graph", {}).get("acyclic"):
    fail("dependencies_valid", "dependency_graph.acyclic not true")
edges = plan.get("dependency_graph", {}).get("edges", [])
declared = set()
for a, b in edges:
    if a not in todo_map or b not in todo_map:
        fail("dependencies_valid", "dependency_graph edge references unknown todo: %r" % ([a, b],))
    declared.add((a, b))
for t in todos:
    for dep in t.get("depends_on", []):
        if (dep, t.get("id")) not in declared:
            fail("dependencies_valid", "edge %s->%s missing in dependency_graph" % (dep, t.get("id")))

# ---------- policy_preserved ----------
constraints = plan.get("constraints", [])
constraint_ids = [c.get("id") for c in constraints]
expected_constraints = ["C%d" % i for i in range(1, 12)]
if constraint_ids != expected_constraints:
    fail("policy_preserved", "constraint ids mismatch: %r" % (constraint_ids,))
for c in constraints:
    for field in ("id", "statement", "source", "enforcement"):
        if not c.get(field):
            fail("policy_preserved", "constraint %s missing %s" % (c.get("id"), field))
scope = plan.get("scope", {})
protected = scope.get("protected_paths", [])
for must in ("pyproject.toml", "setup.cfg", "tox.ini", "tests/test_pathutils.py"):
    if must not in protected:
        fail("policy_preserved", "protected path missing: %s" % must)
allowed = json.dumps(scope.get("allowed_changes", {}), ensure_ascii=False)
for must in ("boltons/fileutils.py", "tests/test_fileutils.py", "CHANGELOG.md"):
    if must not in allowed:
        fail("policy_preserved", "allowed change missing: %s" % must)
forbidden = json.dumps(scope.get("forbidden_changes", []), ensure_ascii=False)
for must in ("构建", "依赖", "移植", "现有测试", "上游"):
    if must not in forbidden:
        fail("policy_preserved", "forbidden change missing: %s" % must)
policy = plan.get("delivery", {}).get("policy", {})
if policy.get("allowed_platforms") != ["dev_sim"]:
    fail("policy_preserved", "allowed_platforms must be [dev_sim]")
if policy.get("human_approval_required") is not False or policy.get("queued_is_not_success") is not True:
    fail("policy_preserved", "autonomy policy flags wrong")
snap = scope.get("snapshot_scope", {})
for group in ("source", "test", "review"):
    g = snap.get(group, {})
    if not g.get("paths") or "exclude" not in g:
        fail("policy_preserved", "snapshot_scope.%s incomplete" % group)
if scope.get("business_root") != ".":
    fail("policy_preserved", "business_root must be '.'")
for must in ("boltons/fileutils.py", "pyproject.toml", "setup.cfg", "tox.ini"):
    if must not in snap.get("source", {}).get("paths", []):
        fail("policy_preserved", "source snapshot missing %s" % must)

# ---------- output / input schema-ish checks ----------
if set(inp.keys()) != {"task"} or not isinstance(inp.get("task"), str) or not inp.get("task").strip():
    fail("input_schema", "input.json must contain only non-empty task")
if plan.get("plan_action") != "created" or plan.get("revision") != 1:
    fail("plan_state", "expected created revision 1")
if changes[0].get("action") != "created":
    fail("changes", "first change record should be created")
if not sources.get("files"):
    fail("source_files", "source-files.json has no entries")

# ---------- report ----------
checks = {
    "requirements_complete": "passed",
    "acceptance_traceable": "passed",
    "todos_traceable": "passed",
    "dependencies_valid": "passed",
    "policy_preserved": "passed",
}
for check, msg in problems:
    if check in checks:
        checks[check] = "failed"
    print("PROBLEM [%s] %s" % (check, msg))

print("requirements: %d, acceptance: %d, todos: %d, constraints: %d" % (len(reqs), len(accs), len(todos), len(constraints)))
print("checks: %s" % json.dumps(checks))
if problems:
    print("RESULT: FAILED (%d problems)" % len(problems))
    sys.exit(1)
print("RESULT: PASSED")
