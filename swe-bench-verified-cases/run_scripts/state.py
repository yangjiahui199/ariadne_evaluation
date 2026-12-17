"""Validate persisted run generations and their independent scoring evidence."""

from pathlib import Path
import threading
import uuid

from run_scripts.common import ROOT, BenchmarkError, RunDirectoryRemoved, inside, object_hash, read_json, sha256

TERMINAL = {'finished', 'finished_with_errors'}
READ_ERRORS = (OSError, ValueError, KeyError, TypeError, AttributeError, BenchmarkError)


def optional_json(path):
    try:
        value = read_json(path)
        return value if isinstance(value, dict) else None
    except READ_ERRORS:
        return None


def directory_identity(path):
    try:
        stat = Path(path).stat()
        generation = Path(path) / '.generation'
        return (stat.st_dev, stat.st_ino, generation.read_text() if generation.is_file() else None)
    except OSError:
        return None


class RunControl:
    """Cancel the old worker when its repeat is deleted or replaced."""

    def __init__(self, repeat):
        self.repeat = Path(repeat)
        self.run_id = str(uuid.uuid4())
        self.identity = None
        self.canceled = threading.Event()

    def bind(self, run_id=None):
        if run_id is not None:
            self.run_id = run_id
        self.identity = directory_identity(self.repeat)
        if self.identity is None:
            raise RunDirectoryRemoved('Run directory was removed before initialization completed')

    def removed(self):
        return self.canceled.is_set() or (self.identity is not None and directory_identity(self.repeat) != self.identity)

    def check(self):
        if self.removed():
            self.canceled.set()
            raise RunDirectoryRemoved('Run directory was deleted or replaced')


def finish_problem(repeat):
    repeat = Path(repeat)
    try:
        result = read_json(repeat / 'result.json')
        marker = read_json(repeat / 'finished.json')
        if result.get('status') not in TERMINAL or result.get('phase') != 'finished':
            return 'Run has no completed terminal candidate'
        if not result.get('run_id') or marker.get('run_id') != result['run_id'] or marker.get('status') != result['status']:
            return 'Completion marker does not match the run'
        if not result.get('ended_at'):
            return 'Run has no recorded end time'
        if (result['case_id'], result['mode'], result['repeat']) != (repeat.parents[1].name, repeat.parent.name, int(repeat.name.removeprefix('repeat-'))):
            return 'Run identity does not match its directory'
        turn = result['turn']
        if turn.get('status') not in {'success', 'failed', 'canceled'} or type(turn.get('exit_code')) is not int:
            return 'Run has no verified terminal model turn'
        command = read_json(repeat / 'evidences/commands/turn-01.command.json')
        if not command.get('ended_at') or command.get('exit_code') != turn['exit_code']:
            return 'Terminal command evidence is missing or inconsistent'
        snapshot = repeat / 'case_snapshot'
        row = read_json(snapshot / 'evaluation/raw_case.json')
        read_json(snapshot / 'environment.json')
        read_json(snapshot / 'evaluation/scoring.json')
        if not (snapshot / 'evaluation/requirements.lock').is_file():
            return 'Frozen requirements are missing'
        if row['instance_id'] != result['case_id'] or object_hash(row) != result['source_sha256']:
            return 'Case snapshot does not match the run'
        candidate = result['candidate']
        patch = inside(ROOT / candidate['path'])
        if not patch.is_relative_to(repeat.resolve()) or not patch.is_file() or sha256(patch) != candidate['sha256']:
            return 'Frozen candidate is missing, changed or belongs to another repeat'
    except READ_ERRORS as error:
        return str(error)
    return None


def finished_record(repeat):
    if finish_problem(repeat) is not None:
        return None
    return optional_json(Path(repeat) / 'result.json')


def collection_record(repeat):
    repeat = Path(repeat)
    try:
        run = finished_record(repeat)
        if run is None:
            return None
        source = repeat / 'collection/collected.json'
        marker = read_json(source.with_name('success.json'))
        facts = read_json(source)
        if marker['sha256'] != sha256(source) or facts['run']['run_id'] != run['run_id'] or marker['run_id'] != run['run_id']:
            return None
        snapshot = repeat / 'case_snapshot'
        signature = object_hash({'run': run['run_id'], 'candidate': run['candidate']['sha256'],
                                 'row': read_json(snapshot / 'evaluation/raw_case.json'),
                                 'environment': read_json(snapshot / 'environment.json'),
                                 'rules': read_json(snapshot / 'evaluation/scoring.json')})
        if facts['input_signature'] != signature or marker['input_signature'] != signature or facts['candidate'] != run['candidate']:
            return None
        if any(not inside(ROOT / item['path']).is_file() or sha256(ROOT / item['path']) != item['sha256'] for item in facts['evidences']):
            return None
        return facts
    except READ_ERRORS:
        return None


def score_record(repeat):
    repeat = Path(repeat)
    try:
        facts = collection_record(repeat)
        if facts is None:
            return None
        source = repeat / 'evaluation/score.json'
        marker = read_json(source.with_name('success.json'))
        score = read_json(source)
        signature = object_hash({'collection': sha256(repeat / 'collection/collected.json'),
                                 'rules': read_json(repeat / 'case_snapshot/evaluation/scoring.json')})
        if marker['sha256'] != sha256(source) or marker['input_signature'] != signature:
            return None
        if marker['run_id'] != facts['run']['run_id'] or score['run']['run_id'] != facts['run']['run_id']:
            return None
        return score
    except READ_ERRORS:
        return None
