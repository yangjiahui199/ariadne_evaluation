"""Dynamic collection/scoring queues and fingerprints for completed executions."""

import asyncio
from collections import deque
import hashlib
import json
import os
from pathlib import Path
import stat
import uuid

from .run import (
    FINISHED, BatchProgress, RunError, append_json, contained, directory_stamp as folder_stamp,
    execution_lock, obj, role_running, utc,
)
from run_scripts.collector.run_support import ABLATION_MODES, ABLATION_EVIDENCE_FILES, execution_ready


RESCAN_INTERVAL = 30
_FILES = {}


def file_signature(path):
    try:
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode):
            return ('not-regular', info.st_mode, info.st_ino)
        stamp = (info.st_dev, info.st_ino, info.st_mtime_ns, info.st_ctime_ns, info.st_size)
        cached = _FILES.get(path)
        if cached is None or cached[0] != stamp:
            cached = (stamp, hashlib.sha256(path.read_bytes()).hexdigest())
            _FILES[path] = cached
        return cached[1]
    except FileNotFoundError:
        return None
    except OSError as exc:
        return ('unreadable', str(exc))


def tree_signature(root):
    """Fingerprint immutable evidence, including deletions and symlink targets.

    File hashes are cached by inode, size, mtime and ctime; a directory listing
    alone must never certify that archived evidence is unchanged.
    """
    root = Path(root)
    if not root.is_dir() or root.is_symlink():
        return None
    digest = hashlib.sha256()
    for parent, directories, files in os.walk(root, followlinks=False):
        directories.sort()
        for name in sorted([*directories, *files]):
            path = Path(parent)/name
            try:
                info = path.lstat()
                value = os.readlink(path) if stat.S_ISLNK(info.st_mode) else 'directory' if stat.S_ISDIR(info.st_mode) else file_signature(path)
                mode = info.st_mode & 0o7777
            except OSError as error:
                # Dynamic runners may delete/recreate a run between discovery
                # and hashing. Treat it as changed input, not a coordinator crash.
                mode, value = None, ('unreadable', type(error).__name__)
            digest.update(json.dumps([str(path.relative_to(root)), mode, value],
                                     ensure_ascii=True).encode() + b'\n')
    return digest.hexdigest()


def source_signature(job, stage):
    root = job.root
    snapshot = root/'case_snapshot'
    paths = [root/FINISHED, root/'evidences/collect-input.json', root/'evidences/messages.json']
    if not (root/FINISHED).exists():
        paths.append(root/'result.json')
    if job.mode in ABLATION_MODES:
        paths.extend(root/'evidences'/name for name in ABLATION_EVIDENCE_FILES)
    paths.append(snapshot/'case.json')
    if stage == 'score':
        paths.extend([root/'collection/success.json', root/'collection/collected.json'])
    try:
        case = obj(snapshot/'case.json')
        collection = contained(snapshot, case['evaluation']['collection'])
        paths.append(collection)
        definition = obj(collection)
        paths.extend(contained(snapshot, definition[key]) for key in ('instructions', 'criteria', 'output_schema'))
        if stage == 'score':
            scoring = contained(snapshot, case['evaluation']['scoring'])
            paths.append(scoring)
            definition = obj(scoring)
            paths.extend(contained(snapshot, definition[key]) for key in ('instructions', 'output_schema'))
            paths.append(Path(__file__).resolve().parents[1]/'evaluator/check_score.py')
    except (OSError, ValueError, RunError, KeyError, TypeError):
        pass  # Invalid inputs are diagnosed by the stage; edits change the signature.
    values = [folder_stamp(root), [(str(path), file_signature(path)) for path in paths],
              tree_signature(root/'evidences'), tree_signature(snapshot/'evaluation')]
    if stage == 'score':
        values.append(folder_stamp(root/'collection'))
        values.append(tree_signature(root/'collection/verification'))
    return hashlib.sha256(json.dumps(values, sort_keys=True).encode()).hexdigest()


async def process_batch(stage, batch, concurrency, discover, process, lock_fd, upstream_roles):
    directory = 'collection' if stage == 'collect' else 'evaluation'
    queue = deque()
    queued, running, seen = set(), {}, {}
    reported_unfinished = set()
    latest_jobs, unfinished = {}, []
    started = requeued = 0
    events = batch/'postprocess-events.jsonl'
    loop = asyncio.get_running_loop()
    next_scan = loop.time()
    async with BatchProgress(stage, batch, 0, concurrency) as progress:
        def scan():
            nonlocal latest_jobs, unfinished, requeued
            ready, unfinished = discover(batch)
            latest_jobs = {job.label: job for job in [*ready, *unfinished]}
            for job in unfinished:
                if job.label not in reported_unfinished:
                    print(f'[unfinished] {job.label}', flush=True)
                    reported_unfinished.add(job.label)
            for job in ready:
                if job.label in queued or job.label in running:
                    continue
                current = (source_signature(job, stage), folder_stamp(job.root/directory))
                if stage == 'score' and not (job.root/'collection/success.json').is_file():
                    # Do not occupy scoring slots while a collector still owns
                    # this run. A new collection marker will change the input.
                    seen[job.label] = (*current, 'uncollected')
                    continue
                previous = seen.get(job.label)
                if previous is not None and previous[:2] == current:
                    continue
                queue.append(job)
                queued.add(job.label)
                progress.total += 1
                if previous is not None:
                    requeued += 1
                    print(f'[requeue {stage}] {job.label}: inputs or {directory}/ changed', flush=True)

        async def execute(job):
            with progress.job(job.label, job.root/directory) as active:
                async with execution_lock(batch, job.label, lock_fd) as lease:
                    signature = source_signature(job, stage)
                    previous = seen.get(job.label)
                    refresh = previous is not None and previous[0] != signature
                    before = folder_stamp(job.root/directory)
                    attempt = uuid.uuid4().hex
                    append_json(events, dict(event=f'{stage}.started', occurred_at=utc(),
                                             label=job.label, attempt_id=attempt))
                    try:
                        if not job.root.is_dir() or not execution_ready(job.root):
                            result = 'unfinished'
                        else:
                            result = await process(job, lease, refresh)
                    except Exception as exc:
                        print(f'[failed] {job.label}: {exc}', flush=True)
                        result = 'failed'
                    append_json(events, dict(event=f'{stage}.ended', occurred_at=utc(),
                                             label=job.label, attempt_id=attempt, result=result))
                    output = active.output_stamp or before or folder_stamp(job.root/directory)
                    return signature, output, result

        try:
            while True:
                for label, task in list(running.items()):
                    if task.done():
                        seen[label] = task.result()
                        del running[label]
                if loop.time() >= next_scan or (not running and not queue):
                    scan()
                    next_scan = loop.time() + RESCAN_INTERVAL
                while queue and len(running) < concurrency:
                    job = queue.popleft()
                    queued.remove(job.label)
                    started += 1
                    running[job.label] = asyncio.create_task(execute(job))
                upstream = any(role_running(batch, role) for role in upstream_roles)
                if not running and not queue and not upstream:
                    break
                delay = max(0, next_scan - loop.time())
                if running:
                    await asyncio.wait(running.values(), timeout=delay, return_when=asyncio.FIRST_COMPLETED)
                else:
                    await asyncio.sleep(delay)
        finally:
            for task in running.values():
                task.cancel()
            await asyncio.gather(*running.values(), return_exceptions=True)
    results = [value[2] for label, value in seen.items() if label in latest_jobs]
    counts = {key: results.count(key) for key in ('collected', 'scored', 'skipped', 'uncollected', 'failed')}
    counts.update(unfinished=len(unfinished), started=started, requeued=requeued)
    return counts
