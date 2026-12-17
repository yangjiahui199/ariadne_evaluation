"""Exercise live directory deletion with isolated cases and local adapters."""

import asyncio
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout, suppress
import io
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from run_scripts.ablation import adapters, run


class DynamicRunnerTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.auth_home = self.root/'auth-home'
        self.auth_home.mkdir()
        (self.auth_home/'auth.json').write_text(json.dumps({'auth_mode':'trae','trae':{'user_id':'test-user'}}))
        self.batch = self.root/'batch'
        self.batch.mkdir()
        self.depends = self.root/'depends'
        for name in [run.WORKFLOW_DEPENDENCY, 'dev-sim']:
            directory = self.depends/name
            directory.mkdir(parents=True)
            (directory/'version.txt').write_text('old template')
        self.calls = Counter()
        self.messages = {}
        self.releases = {}
        self.entered = {}
        self.fail_first = set()
        self.active = self.peak = 0

    def pool_file(self, concurrency):
        path = self.root/'experiment.json'
        run.write_json(path, {'trae_homes':[{'id':'test', 'home':str(self.auth_home), 'concurrency':concurrency}]})
        return path

    def case(self, name, tasks=('old message',)):
        root = self.root/'cases'/name
        (root/'setup').mkdir(parents=True)
        (root/'setup/source.txt').write_text('old setup')
        self.update_case(root, tasks)
        return root

    def update_case(self, root, tasks):
        (root/'evaluation').mkdir(exist_ok=True)
        (root/'evaluation/scoring.json').write_text(json.dumps({'deliveries': [
            {'delivery_id': 'delivery', 'message_orders': list(range(1, len(tasks)+1))}]}))
        (root/'case.json').write_text(json.dumps({
            'messages': [{'order': i, 'type': 'text', 'task': text} for i, text in enumerate(tasks, 1)],
            'setups': [{'order': 1, 'type': 'directory', 'operate': 'copy_as_workdir', 'path': 'setup'}],
            'evaluation': {'scoring': 'evaluation/scoring.json'}}))

    def job(self, name, case, mode='ariadne_skill_only', repeat=1):
        return run.Job(name, case, {'id': mode, 'git_baseline': False}, repeat)

    def factory(self, mode, workspace, evidence, runtime, call, trae_home=None):
        label = str(workspace.parent.relative_to(self.batch))
        self.calls[label] += 1
        execution = self.calls[label]
        self.messages[label, execution] = []
        owner = self

        class Adapter:
            async def start(self):
                pass

            async def send(self, number, text, *, task_file=None, allow_waiting=False):
                owner.messages[label, execution].append(text)
                owner.active += 1
                owner.peak = max(owner.peak, owner.active)
                try:
                    if label in owner.releases:
                        owner.entered[label].set()
                        await owner.releases[label].wait()
                    failed = label in owner.fail_first and execution == 1
                    return {'status': 'failed' if failed else 'success', 'exit_code': 1 if failed else 0,
                            'received_at': run.utc(), 'responded_at': run.utc(),
                            'turn_ended_at': run.utc(), 'response': text}
                finally:
                    owner.active -= 1

        return Adapter()

    async def wait_until(self, predicate):
        async def wait():
            while not predicate():
                await asyncio.sleep(0.005)
        await asyncio.wait_for(wait(), 5)

    def events(self, kind=None):
        path = self.batch/'run-events.jsonl'
        rows = [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []
        return [row for row in rows if kind is None or row['event'] == kind]

    def run_scenario(self, scenario):
        with (patch('run_scripts.ablation.run.RESCAN_INTERVAL', 0.01), patch('run_scripts.ablation.run.DEPENDS', self.depends),
              patch('run_scripts.ablation.run.model_env', return_value=dict(os.environ, TRAECLI_HOME=str(self.root/'test-runtime'))),
              patch.object(adapters, 'make_adapter', side_effect=self.factory),
              redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO())):
            return asyncio.run(scenario())

    def test_exact_mode_repeat_reruns_with_new_case_and_template_and_no_duplicates(self):
        case = self.case('target')
        targets = [self.job('target', case, mode, repeat)
                   for mode in ['ariadne_skill_only', 'ariadne_full'] for repeat in [1, 2]]
        slow_case = self.case('slow')
        blockers = [self.job(f'slow-{i}', slow_case) for i in [1, 2]]
        target = targets[-1]
        self.fail_first.add(target.label)

        async def scenario():
            for job in blockers:
                self.releases[job.label] = asyncio.Event()
                self.entered[job.label] = asyncio.Event()
            task = asyncio.create_task(run.run_batch(self.pool_file(2), targets+blockers, self.batch, -1))
            try:
                await self.wait_until(lambda: all((self.batch/j.label/'finished.json').exists() for j in targets)
                                      and all(self.entered[j.label].is_set() for j in blockers))
                self.assertEqual(json.loads((self.batch/target.label/'finished.json').read_text())['status'],
                                 'finished_with_errors')
                siblings = {j.label: run.digest_path(self.batch/j.label) for j in targets[:-1]}
                self.update_case(case, ('new message one', 'new message two'))
                (case/'setup/source.txt').write_text('new setup')
                (self.depends/run.WORKFLOW_DEPENDENCY/'version.txt').write_text('new template')
                shutil.rmtree(self.batch/target.label)
                await self.wait_until(lambda: len(self.events('run.requeued')) == 1)
                await asyncio.sleep(0.04)
                self.assertEqual(len(self.events('run.requeued')), 1)
                self.assertEqual(self.calls[target.label], 1)  # Both slots are still occupied.
                self.releases[blockers[0].label].set()
                await self.wait_until(lambda: (self.batch/target.label/'finished.json').exists())
                self.assertEqual(self.calls[target.label], 2)
                self.assertEqual(self.messages[target.label, 2], ['new message one', 'new message two'])
                self.assertEqual((self.batch/target.label/'workspace/source.txt').read_text(), 'new setup')
                self.assertEqual((self.batch/target.label/'workspace/.ariadne/version.txt').read_text(), 'new template')
                for label, digest in siblings.items():
                    self.assertEqual(self.calls[label], 1)
                    self.assertEqual(run.digest_path(self.batch/label), digest)
                # The same exact key can be deleted again after its rerun ends.
                shutil.rmtree(self.batch/target.label)
                await self.wait_until(lambda: self.calls[target.label] == 3
                                      and (self.batch/target.label/'finished.json').exists())
                self.assertEqual(len(self.events('run.requeued')), 2)
                self.releases[blockers[1].label].set()
                stats = await asyncio.wait_for(task, 5)
                self.assertEqual((stats['planned'], stats['started'], stats['reruns']), (6, 8, 2))
                self.assertEqual((stats['new_errors'], stats['successful'], stats['errors']), (1, 6, 0))
                starts = self.events('run.started')
                self.assertEqual(len({row['attempt_id'] for row in starts}), 8)
                self.assertEqual(self.peak, 2)
            finally:
                task.cancel()
                with suppress(asyncio.CancelledError):
                    await task

        self.run_scenario(scenario)

    def test_replaced_previously_finished_run_is_eligible_while_other_run_is_active(self):
        case = self.case('previous')
        previous = self.job('previous', case, 'ariadne_full', 3)
        repeat = self.batch/previous.label
        repeat.mkdir(parents=True)
        run.write_json(repeat/'finished.json', {'status': 'finished_with_errors', 'case_id': previous.case_id,
                                              'mode': previous.mode['id'], 'repeat': previous.repeat})
        blocker = self.job('slow', self.case('slow'))

        async def scenario():
            self.releases[blocker.label] = asyncio.Event()
            self.entered[blocker.label] = asyncio.Event()
            task = asyncio.create_task(run.run_batch(self.pool_file(2), [previous, blocker], self.batch, -1))
            try:
                await self.wait_until(lambda: self.entered[blocker.label].is_set())
                shutil.rmtree(repeat)
                repeat.mkdir()  # A late writer recreated an empty directory at the old path.
                await self.wait_until(lambda: (repeat/'finished.json').exists())
                self.assertEqual(self.calls[previous.label], 1)
                self.releases[blocker.label].set()
                stats = await asyncio.wait_for(task, 5)
                self.assertEqual((stats['skipped'], stats['started'], stats['reruns'], stats['errors']), (1, 2, 1, 0))
            finally:
                task.cancel()
                with suppress(asyncio.CancelledError):
                    await task

        self.run_scenario(scenario)

    def test_failed_directory_or_deleted_marker_alone_does_not_trigger_retry(self):
        target = self.job('target', self.case('target'))
        blocker = self.job('slow', self.case('slow'))
        self.fail_first.add(target.label)

        async def scenario():
            self.releases[blocker.label] = asyncio.Event()
            self.entered[blocker.label] = asyncio.Event()
            task = asyncio.create_task(run.run_batch(self.pool_file(2), [target, blocker], self.batch, -1))
            try:
                await self.wait_until(lambda: (self.batch/target.label/'finished.json').exists()
                                      and self.entered[blocker.label].is_set())
                await asyncio.sleep(0.03)
                self.assertFalse(self.events('run.requeued'))
                (self.batch/target.label/'finished.json').unlink()
                await asyncio.sleep(0.03)
                self.assertFalse(self.events('run.requeued'))
                self.assertEqual(self.calls[target.label], 1)
                self.releases[blocker.label].set()
                stats = await asyncio.wait_for(task, 5)
                self.assertEqual((stats['reruns'], stats['errors']), (0, 1))
            finally:
                task.cancel()
                with suppress(asyncio.CancelledError):
                    await task

        self.run_scenario(scenario)

    def test_deleted_active_run_is_not_restarted_before_exit_or_cleanup(self):
        target = self.job('target', self.case('target'))

        async def scenario():
            entered = asyncio.Event()
            release = asyncio.Event()
            cleanup_pending = True
            calls = 0

            async def execute(job, repeat, lock_fd):
                nonlocal calls
                calls += 1
                if calls == 1:
                    run.CURRENT_JOB.get().child = {'pid': 123, 'pid_start': 'fake'}
                    entered.set()
                    await release.wait()
                    return False
                run.write_json(repeat/'finished.json', {'status': 'finished', 'case_id': job.case_id,
                                                       'mode': job.mode['id'], 'repeat': job.repeat})
                return True

            with (patch('run_scripts.ablation.run.run_one', side_effect=execute),
                  patch('run_scripts.ablation.run.alive', side_effect=lambda _: cleanup_pending),
                  patch('run_scripts.ablation.run.group_alive', return_value=False)):
                task = asyncio.create_task(run.run_batch(self.pool_file(2), [target], self.batch, -1))
                try:
                    await asyncio.wait_for(entered.wait(), 5)
                    shutil.rmtree(self.batch/target.label)
                    await asyncio.sleep(0.03)
                    self.assertEqual(calls, 1)
                    release.set()
                    await asyncio.sleep(0.03)
                    self.assertEqual(calls, 1)
                    self.assertFalse(task.done())
                    cleanup_pending = False
                    stats = await asyncio.wait_for(task, 5)
                    self.assertEqual((calls, stats['reruns'], stats['errors']), (2, 1, 0))
                finally:
                    task.cancel()
                    with suppress(asyncio.CancelledError):
                        await task

        self.run_scenario(scenario)


if __name__ == '__main__':
    unittest.main()
