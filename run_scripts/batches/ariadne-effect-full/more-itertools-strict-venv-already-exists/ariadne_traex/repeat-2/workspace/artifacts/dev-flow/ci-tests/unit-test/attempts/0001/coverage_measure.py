import json
import linecache
import os
import sys
import unittest

root = os.getcwd()
sys.path.insert(0, root)  # ensure the workspace (tests/more_itertools) is importable
target_prefix = os.path.abspath('more_itertools') + os.sep

counts = {}  # filename -> {lineno: hit_count}


def ltrace(frame, event, arg):
    if event == 'line':
        fn = frame.f_code.co_filename
        d = counts.setdefault(fn, {})
        d[frame.f_lineno] = d.get(frame.f_lineno, 0) + 1
    return ltrace


def gtrace(frame, event, arg):
    if event == 'call' and frame.f_code.co_filename.startswith(target_prefix):
        return ltrace
    return None


loader = unittest.TestLoader()
suite = loader.discover('tests')

sys.settrace(gtrace)
try:
    runner = unittest.TextTestRunner(stream=open(os.devnull, 'w'), verbosity=0)
    result = runner.run(suite)
finally:
    sys.settrace(None)

import trace as _trace

per_file = []
total_hits = 0
total_lines = 0
for filename in sorted(counts):
    if not filename.startswith(target_prefix):
        continue
    lines_hit = counts[filename]
    lnotab = _trace._find_executable_linenos(filename)
    source = linecache.getlines(filename)
    n_hits = 0
    n_lines = 0
    for lineno, line in enumerate(source, 1):
        if lineno in lines_hit:
            n_hits += 1
            n_lines += 1
        elif lineno in lnotab and _trace.PRAGMA_NOCOVER not in line:
            n_lines += 1
    total_hits += n_hits
    total_lines += n_lines
    per_file.append({
        "file": os.path.relpath(filename, root),
        "covered_lines": n_hits,
        "executable_lines": n_lines,
        "statement_coverage_percent": round(100.0 * n_hits / n_lines, 2) if n_lines else 0.0,
    })

out = {
    "method": "stdlib sys.settrace line tracing, statement coverage, scoped to more_itertools package",
    "scope": "more_itertools",
    "statement_coverage_percent": round(100.0 * total_hits / total_lines, 2) if total_lines else 0.0,
    "covered_lines": total_hits,
    "executable_lines": total_lines,
    "tests_run": result.testsRun,
    "tests_ok": result.wasSuccessful(),
    "per_file": per_file,
}
print(json.dumps(out, indent=2, sort_keys=True))
