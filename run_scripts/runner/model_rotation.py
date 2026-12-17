"""Idle-output monitoring and ordered model retries for postprocessing only."""

import argparse
import asyncio
from contextlib import suppress
import shutil

from run_scripts.runner.run import (
    CURRENT_JOB, RunError, alive, append_json, command as run_command,
    group_alive, obj, require, utc,
)
from run_scripts.runner.postprocess import folder_stamp, source_signature


IDLE_TIMEOUT_SECONDS = 30 * 60
IDLE_POLL_SECONDS = 5


class OutputIdleTimeout(RunError):
    def __init__(self, seconds):
        super().__init__(f'TRAE produced no stdout/stderr output for {seconds:g} seconds')
        self.seconds = seconds
        self.output_stamp = None


def parse_models(value):
    if value is None:
        return [None]
    require(isinstance(value, str) and value.strip(), '--model must not be empty')
    models = [name.strip() for name in value.split(',')]
    require(all(models), '--model must contain nonempty comma-separated model names')
    return models


def output_sizes(paths):
    sizes = []
    for path in paths:
        try:
            sizes.append(path.stat().st_size)
        except FileNotFoundError:
            sizes.append(0)
    return tuple(sizes)


async def _reap_command(task, childfile):
    task.cancel()
    with suppress(asyncio.CancelledError):
        await task
    # command() normally reaps the supervisor before returning. If its bounded
    # cleanup wait expires, keep the job and lease until that supervisor exits.
    if childfile.is_file():
        owner = obj(childfile)
        while alive(owner) or group_alive(owner):
            await asyncio.sleep(1)
        if childfile.is_file() and obj(childfile) == owner:
            childfile.unlink()
        active = CURRENT_JOB.get()
        if active is not None and active.child == owner:
            active.child = None


async def cancel_and_reap(task, childfile):
    # CancelledError from the command is expected; cancellation of our caller
    # must survive cleanup and must never turn into a model retry.
    cleanup = asyncio.create_task(_reap_command(task, childfile))
    interrupted = False
    try:
        while not cleanup.done():
            try:
                await asyncio.shield(cleanup)
            except asyncio.CancelledError:
                interrupted = True
        cleanup.result()
    finally:
        if interrupted:
            raise asyncio.CancelledError


async def monitored_command(argv, cwd, env, logs, childfile, lock_fd, prompt=None):
    loop = asyncio.get_running_loop()
    last_output = loop.time()
    paths = (logs.with_suffix('.stdout'), logs.with_suffix('.stderr'))
    sizes = (0, 0)
    task = asyncio.create_task(run_command(argv, cwd, env, logs, childfile, lock_fd, prompt))
    try:
        while True:
            remaining = IDLE_TIMEOUT_SECONDS - (loop.time() - last_output)
            done, _ = await asyncio.wait([task], timeout=max(0, min(IDLE_POLL_SECONDS, remaining)))
            if done:
                return await task
            current = output_sizes(paths)
            if current != sizes:
                sizes = current
                last_output = loop.time()
            elif loop.time() - last_output >= IDLE_TIMEOUT_SECONDS:
                await cancel_and_reap(task, childfile)
                raise OutputIdleTimeout(IDLE_TIMEOUT_SECONDS)
    except BaseException:
        if not task.done():
            await cancel_and_reap(task, childfile)
        raise


async def retry_models(stage, job, args, lock_fd, attempt):
    models = parse_models(args.model)
    directory = job.root/('collection' if stage == 'collect' else 'evaluation')
    run_stamp = folder_stamp(job.root)
    signature = source_signature(job, stage)
    index = 0
    rotation = 0
    while True:
        options = argparse.Namespace(**{**vars(args), 'model': models[index]})
        try:
            return await attempt(job, options, lock_fd)
        except OutputIdleTimeout as error:
            require(folder_stamp(job.root) == run_stamp and source_signature(job, stage) == signature,
                    'execution or postprocessing inputs changed; refusing to retry the old run')
            require(error.output_stamp is not None and folder_stamp(directory) == error.output_stamp,
                    'postprocessing directory changed; refusing to delete a replacement directory')
            child = directory/'.child.json'
            if child.exists():
                owner = obj(child)
                require(not alive(owner) and not group_alive(owner),
                        'previous TRAE subprocesses are still cleaning up')
            previous = models[index]
            index = (index + 1) % len(models)
            rotation += 1
            shutil.rmtree(directory)
            active = CURRENT_JOB.get()
            if active is not None:
                active.output_stamp = None
            append_json(job.root.parents[2]/'postprocess-events.jsonl', dict(
                event=f'{stage}.model_rotated', occurred_at=utc(), label=job.label,
                rotation=rotation, previous_model=previous, next_model=models[index],
                idle_seconds=error.seconds))
            print(f'[model rotation {stage}] {job.label}: {previous or "CLI default"} -> '
                  f'{models[index] or "CLI default"}; no output for {error.seconds:g}s; '
                  f'cleared {directory.name}/ and restarting', flush=True)
            await asyncio.sleep(0)
