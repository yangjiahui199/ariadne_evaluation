"""Load the pinned, unmodified official scoring and Python parser implementation."""

from pathlib import Path
import sys
from types import SimpleNamespace

from run_scripts.common import ROOT, read_json, sha256, BenchmarkError

UPSTREAM = ROOT / 'run_scripts/depends/upstream'
sys.path.insert(0, str(UPSTREAM))
from swebench.harness import grading
from swebench.harness import constants


def verify_sources():
    manifest = read_json(UPSTREAM / 'source.json')
    for item in manifest['files']:
        if sha256(ROOT / item['local_path']) != item['sha256']:
            raise BenchmarkError(f'Official grading source changed: {item["local_path"]}')
    return manifest['revision']


def test_spec(row, environment):
    import json
    return SimpleNamespace(instance_id=row['instance_id'], repo=row['repo'], version=row['version'],
                           FAIL_TO_PASS=json.loads(row['FAIL_TO_PASS']), PASS_TO_PASS=json.loads(row['PASS_TO_PASS']),
                           log_parser=environment['log_parser'], eval_type=constants.EvalType.PASS_AND_FAIL.value)


def grade(row, environment, patch, log):
    verify_sources()
    normalization = environment.get('log_normalization')
    if normalization in {'django_unittest_identifier_aliases', 'pytest_verbose_status_aliases'}:
        from run_scripts.log_normalization import django_aliases, pytest_status_aliases
        processor = django_aliases if normalization == 'django_unittest_identifier_aliases' else pytest_status_aliases
        raw = Path(log).with_name('test-output.raw.log')
        expected, aliases = processor(raw.read_text(encoding='utf-8'))
        if Path(log).read_text(encoding='utf-8') != expected:
            raise BenchmarkError('Result aliases differ from the original observed log')
    spec = test_spec(row, environment)
    report = grading.get_eval_report(spec, {'instance_id': row['instance_id'], 'model_patch': patch}, str(log), True)
    statuses, valid = grading.get_logs_eval(spec, str(log))
    return {'official_report': report[row['instance_id']], 'status_map': statuses, 'valid_test_run': valid}
