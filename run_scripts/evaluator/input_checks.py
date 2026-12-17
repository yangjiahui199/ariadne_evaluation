"""Evaluator-local preflight checks on the collection handoff."""

from dataclasses import dataclass
from pathlib import Path
import re
import shutil

from run_scripts.evaluator.check_score import indexed, instant, resolve_event
from run_scripts.runner.run import ID, alive, group_alive, obj, require
from run_scripts.collector.run_support import MODES, execution_ready, validate_completion_mode


REPEAT = re.compile(r'repeat-([1-9][0-9]*)')
TIMES = ('sent_at', 'received_at', 'responded_at', 'turn_ended_at')


@dataclass(frozen=True)
class Job:
    root: Path
    case_id: str
    mode: str
    repeat: int

    @property
    def label(self):
        return f'{self.case_id}/{self.mode}/{self.root.name}'

    @property
    def identity(self):
        return {'case_id': self.case_id, 'mode': self.mode, 'repeat': self.repeat}


def directories(root):
    try:
        return sorted(p for p in root.iterdir() if not p.is_symlink() and p.is_dir())
    except FileNotFoundError:
        return []


def discover(batch):
    ready, unfinished = [], []
    for case in directories(batch):
        if ID.fullmatch(case.name) is None:
            continue
        for mode in directories(case):
            if mode.name not in MODES:
                continue
            for repeat in directories(mode):
                match = REPEAT.fullmatch(repeat.name)
                if match is None:
                    continue
                job = Job(repeat, case.name, mode.name, int(match[1]))
                (ready if execution_ready(repeat) else unfinished).append(job)
    return ready, unfinished


def file(path):
    require(path.is_file() and not path.is_symlink(), f'expected a regular file: {path}')
    return path


def folder(path):
    require(path.is_dir() and not path.is_symlink(), f'expected a local directory: {path}')
    return path


def validate_collection(report, validator, run, messages, criteria, repeat):
    # Publication and scoring must enforce the same collection contract.
    from run_scripts.collector.collect import validate
    index = repeat/'collection/tool-events.json'
    validate(report, validator, run, messages, criteria, repeat,
             event_index=obj(index) if index.is_file() else None)
    return


def validate_evidence(value, repeat):
    from run_scripts.collector.facts import validate_evidence as check
    check(value, repeat)


def reset(collection):
    if collection.exists() or collection.is_symlink():
        folder(collection)
        child = collection/'.child.json'
        if child.exists() or child.is_symlink():
            owner = obj(file(child))
            require(not alive(owner) and not group_alive(owner), f'previous collector still active: {collection}')
        shutil.rmtree(collection)
    collection.mkdir()


def make_validator(schema):
    from jsonschema import Draft202012Validator, FormatChecker
    from referencing import Registry

    checker = FormatChecker()

    @checker.checks('date-time', raises=ValueError)
    def utc_datetime(value):
        if isinstance(value, str):
            instant(value)
        return True

    Draft202012Validator.check_schema(schema)
    # An empty registry avoids fetching remote refs during validation.
    return Draft202012Validator(schema, format_checker=checker, registry=Registry())
