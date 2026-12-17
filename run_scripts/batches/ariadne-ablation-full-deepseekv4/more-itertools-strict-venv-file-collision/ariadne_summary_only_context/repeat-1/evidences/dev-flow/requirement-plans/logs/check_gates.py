#!/usr/bin/env python3
"""Five-gate self-check for the requirement_plan node.

Reads plan.json and verifies:
  1. requirements_complete
  2. acceptance_traceable
  3. todos_traceable
  4. dependencies_valid
  5. policy_preserved

Prints a JSON gate report to stdout. Exit code 0 when all pass, 1 otherwise.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLAN = json.loads((ROOT / "plan.json").read_text())

reqs = {r["id"]: r for r in PLAN["requirements"]}
accs = {a["id"]: a for a in PLAN["acceptance"]}
todos = {t["id"]: t for t in PLAN["todos"]}

problems = {"requirements_complete": [], "acceptance_traceable": [],
            "todos_traceable": [], "dependencies_valid": [],
            "policy_preserved": []}


def add(check, msg):
    problems[check].append(msg)


# ---------------------------------------------------------------- 1
if len(reqs) != len(PLAN["requirements"]):
    add("requirements_complete", "duplicate requirement ids")
for r in PLAN["requirements"]:
    if not r.get("summary") or not r.get("detail"):
        add("requirements_complete", f"requirement {r.get('id')} missing summary/detail")
    if r.get("status") != "active":
        add("requirements_complete", f"requirement {r.get('id')} not active")

# Mandated topic -> requirement id coverage checklist
topics = {
    "keyword-only strict default False": "req-func-strict-param",
    "strict shortfall ValueError + keep complete chunks": "req-func-strict-shortfall",
    "size 0 yields empty list": "req-func-zero-size",
    "None yields rest + ignore later sizes": "req-func-none-rest",
    "no leftover input check": "req-func-no-leftover-check",
    "lazy per-chunk no pre-read": "req-func-lazy",
    "update docstring": "req-doc",
    "update type stub": "req-type-stub",
    "new tests (strict/default/boundary)": "req-test-new",
    "preserve existing tests": "req-test-preserve",
    "venv --without-pip": "req-env-venv",
    "preserve existing env files": "req-env-preserve",
    "unittest discover": "req-env-unittest",
    "compileall": "req-env-compileall",
    "dev_sim CI": "req-delivery-ci",
    "dev_sim AB (user-requested)": "req-delivery-ab",
    "dev_sim CD (user-requested)": "req-delivery-cd",
}
for topic, rid in topics.items():
    if rid not in reqs:
        add("requirements_complete", f"missing requirement for topic: {topic}")

# ---------------------------------------------------------------- 2
if len(accs) != len(PLAN["acceptance"]):
    add("acceptance_traceable", "duplicate acceptance ids")
for a in PLAN["acceptance"]:
    if not a.get("criteria"):
        add("acceptance_traceable", f"acceptance {a.get('id')} missing criteria")
    if not a.get("requirement_ids"):
        add("acceptance_traceable", f"acceptance {a.get('id')} maps to no requirement")
    for rid in a.get("requirement_ids", []):
        if rid not in reqs:
            add("acceptance_traceable", f"acceptance {a.get('id')} references unknown requirement {rid}")

# every requirement covered by at least one acceptance
covered = set()
for a in PLAN["acceptance"]:
    covered.update(a.get("requirement_ids", []))
for rid in reqs:
    if rid not in covered:
        add("acceptance_traceable", f"requirement {rid} not covered by any acceptance")

# ---------------------------------------------------------------- 3
if len(todos) != len(PLAN["todos"]):
    add("todos_traceable", "duplicate todo ids")
for t in PLAN["todos"]:
    if not t.get("completion"):
        add("todos_traceable", f"todo {t.get('id')} missing completion")
    rid = t.get("requirement_ids", [])
    aid = t.get("acceptance_ids", [])
    if not rid and not aid:
        add("todos_traceable", f"todo {t.get('id')} maps to no requirement/acceptance")
    for x in rid:
        if x not in reqs:
            add("todos_traceable", f"todo {t.get('id')} references unknown requirement {x}")
    for x in aid:
        if x not in accs:
            add("todos_traceable", f"todo {t.get('id')} references unknown acceptance {x}")

# every actionable requirement covered by a todo
todo_req_coverage = set()
for t in PLAN["todos"]:
    todo_req_coverage.update(t.get("requirement_ids", []))
for rid in reqs:
    if rid not in todo_req_coverage:
        add("todos_traceable", f"requirement {rid} not mapped to any todo")

# every acceptance covered by a todo
todo_acc_coverage = set()
for t in PLAN["todos"]:
    todo_acc_coverage.update(t.get("acceptance_ids", []))
for aid in accs:
    if aid not in todo_acc_coverage:
        add("todos_traceable", f"acceptance {aid} not mapped to any todo")

# ---------------------------------------------------------------- 4
# referenced deps exist
for t in PLAN["todos"]:
    for d in t.get("depends_on", []):
        if d not in todos:
            add("dependencies_valid", f"todo {t.get('id')} depends on unknown {d}")

# acyclicity
state = {}
def visit(nid, path):
    if state.get(nid) == 2:
        return
    if state.get(nid) == 1:
        add("dependencies_valid", "dependency cycle: " + " -> ".join(path + [nid]))
        return
    state[nid] = 1
    for d in todos[nid].get("depends_on", []):
        if d in todos:
            visit(d, path + [nid])
    state[nid] = 2

for nid in todos:
    visit(nid, [])

# AB/CD TODO presence
if "todo-ab" not in todos:
    add("dependencies_valid", "missing todo-ab")
if "todo-cd" not in todos:
    add("dependencies_valid", "missing todo-cd")
if "todo-ab" in todos and "todo-ci" not in todos["todo-ab"].get("depends_on", []):
    add("dependencies_valid", "todo-ab must depend on todo-ci")
if "todo-cd" in todos:
    cd_deps = todos["todo-cd"].get("depends_on", [])
    if "todo-ci" not in cd_deps:
        add("dependencies_valid", "todo-cd must depend on todo-ci")
    if "todo-ab" not in cd_deps:
        add("dependencies_valid", "todo-cd must depend on todo-ab (user requires both)")

# ---------------------------------------------------------------- 5
deliv = PLAN.get("constraints", {}).get("delivery", {})
if deliv.get("ab_required") is not True:
    add("policy_preserved", "ab_required must be true (user requested AB)")
if deliv.get("cd_required") is not True:
    add("policy_preserved", "cd_required must be true (user requested CD)")
if deliv.get("ab_source") != "user-request":
    add("policy_preserved", "ab_source must be user-request")
if deliv.get("cd_source") != "user-request":
    add("policy_preserved", "cd_source must be user-request")

allowed = PLAN.get("constraints", {}).get("allowed_modify_dirs", [])
if sorted(allowed) != sorted(["more_itertools/", "tests/"]):
    add("policy_preserved", "allowed_modify_dirs must be exactly more_itertools/ and tests/")

forb = set(PLAN.get("constraints", {}).get("forbidden_files", []))
for p in [".git/", ".ariadne/", ".trae/", ".codex/", ".claude/", "artifacts/", "docs/"]:
    if p not in forb:
        add("policy_preserved", f"forbidden_files missing protected path {p}")

env = PLAN.get("constraints", {}).get("environment", {})
if env.get("preserve_existing_env_files") is not True:
    add("policy_preserved", "environment.preserve_existing_env_files must be true")
if env.get("venv_command") != "python3 -m venv --without-pip .venv":
    add("policy_preserved", "venv_command mismatch")

cov = PLAN.get("constraints", {}).get("coverage", {})
if cov.get("threshold") is not None:
    add("policy_preserved", "coverage threshold must not be invented (must be null)")

dsim = PLAN.get("constraints", {}).get("dev_sim", {})
if dsim.get("do_not_touch_run_configs") is not True:
    add("policy_preserved", "dev_sim.do_not_touch_run_configs must be true")

# ----------------------------------------------------------------
checks = {k: ("passed" if not v else "failed") for k, v in problems.items()}
passed = all(x == "passed" for x in checks.values())

report = {
    "passed": passed,
    "checks": checks,
    "problems": {k: v for k, v in problems.items() if v},
    "summary": "five gates: " + ", ".join(f"{k}={checks[k]}" for k in checks),
}
print(json.dumps(report, ensure_ascii=False, indent=2))
sys.exit(0 if passed else 1)
