"""Verify case-priority scheduling with held local jobs and no model calls."""

import asyncio
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout, suppress
import io
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from run_scripts.ablation import run

MODES = ('ariadne_full', 'ariadne_no_objective_completion', 'ariadne_summary_only_context', 'ariadne_skill_only')


class PriorityQueueTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.auth_home = self.root/'auth-home'
        self.auth_home.mkdir()
        (self.auth_home/'auth.json').write_text(json.dumps({'auth_mode':'trae','trae':{'user_id':'test-user'}}))

    def jobs(self, cases=('case-a', 'case-b'), repeats=2):
        # Deliberately provide the old case/mode/repeat order: selection must
        # group the four modes of repeat-1 before repeat-2 independently of FIFO.
        return [run.Job(case, self.root/case, {'id': mode}, repeat)
                for case in cases for mode in MODES for repeat in range(1, repeats+1)]

    def queue(self, jobs, pending=None, previously_started=()):
        return run.CasePriorityQueue(jobs, [(j, self.root/j.label) for j in jobs] if pending is None else pending,
                                     previously_started)

    def test_all_modes_of_first_repeat_precede_next_repeat_and_case(self):
        jobs = self.jobs()
        queue = self.queue(jobs)
        selected = [queue.pop_next()[0].label for _ in range(len(jobs))]
        expected = [f'{case}/{mode}/repeat-{repeat}' for case in ['case-a', 'case-b']
                    for repeat in [1, 2] for mode in MODES]
        self.assertEqual(selected, expected)

    def test_active_case_beats_earlier_historical_case(self):
        jobs = self.jobs(repeats=1)
        a, b = jobs[0], jobs[len(MODES)]
        pending = [(j, self.root/j.label) for j in jobs if j not in [a, b]]
        queue = self.queue(jobs, pending, [a.label, b.label])
        self.assertEqual(queue.pop_next({'case-b'})[0].label, f'case-b/{MODES[1]}/repeat-1')

    def test_historical_case_beats_fresh_case_on_resume(self):
        jobs = self.jobs(repeats=1)
        b = jobs[len(MODES)]
        queue = self.queue(jobs, [(j, self.root/j.label) for j in jobs if j != b], [b.label])
        self.assertEqual(queue.pop_next()[0].label, f'case-b/{MODES[1]}/repeat-1')

    def test_unstarted_sibling_modes_precede_rerun_then_next_repeat(self):
        jobs = self.jobs()
        queue = self.queue(jobs)
        first = queue.pop_next()
        second = queue.pop_next({'case-a'})
        self.assertEqual(second[0].label, f'case-a/{MODES[1]}/repeat-1')
        queue.append(first)
        self.assertEqual(queue.pop_next({'case-a'})[0].label, f'case-a/{MODES[2]}/repeat-1')
        self.assertEqual(queue.pop_next({'case-a'})[0].label, f'case-a/{MODES[3]}/repeat-1')
        self.assertEqual(queue.pop_next({'case-a'})[0].label, first[0].label)
        self.assertEqual(queue.pop_next({'case-a'})[0].label, f'case-a/{MODES[0]}/repeat-2')

    def test_case_and_mode_configuration_order_survives_reversed_queue(self):
        jobs = self.jobs(cases=('z-case', 'a-case'), repeats=1)
        queue = self.queue(jobs, [(j, self.root/j.label) for j in reversed(jobs)])
        self.assertEqual([queue.pop_next()[0].label for _ in range(len(jobs))],
                         [f'{case}/{mode}/repeat-1' for case in ['z-case', 'a-case'] for mode in MODES])

    def test_dry_run_plan_lists_case_repeat_then_mode(self):
        experiment = self.root/'experiment'; experiment.mkdir()
        cases = ['jp-jsonl-clean', 'jp-jsonl-history-multi-turn']
        (experiment/'experiment.json').write_text(json.dumps(dict(experiment_id='priority', description='priority test',
            case_ids=cases, repeat=2, trae_homes=[dict(id='test', home=str(self.auth_home), concurrency=4)], modes=[{'id': mode} for mode in MODES])))
        _, jobs = run.plan(experiment)
        self.assertEqual([j.label for j in jobs], [f'{case}/{mode}/repeat-{repeat}' for case in cases
                                                 for repeat in [1, 2] for mode in MODES])


class PrioritySchedulerTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.auth_home = self.root/'auth-home'
        self.auth_home.mkdir()
        (self.auth_home/'auth.json').write_text(json.dumps({'auth_mode':'trae','trae':{'user_id':'test-user'}}))
        self.batch = self.root/'batch'; self.batch.mkdir()
        self.started = []
        self.calls = Counter()
        self.gates = {}

    def pool_file(self, concurrency):
        path = self.root/'experiment.json'
        run.write_json(path, {'trae_homes':[{'id':'test', 'home':str(self.auth_home), 'concurrency':concurrency}]})
        return path

    def jobs(self, cases=('case-a', 'case-b'), repeats=1):
        return [run.Job(case, self.root/case, {'id': mode}, repeat)
                for case in cases for repeat in range(1, repeats+1) for mode in MODES]

    async def perform(self, job, repeat, _lock):
        self.calls[job.label] += 1
        attempt = self.calls[job.label]
        self.started.append(job.label)
        gate = self.gates.get((job.label, attempt))
        if gate is not None:
            await gate.wait()
        run.write_json(repeat/run.FINISHED, dict(status='finished', case_id=job.case_id,
                                               mode=job.mode['id'], repeat=job.repeat))
        return True

    def hold(self, jobs):
        self.gates = {(j.label, 1): asyncio.Event() for j in jobs}

    def release_all(self):
        for gate in self.gates.values(): gate.set()

    async def until(self, predicate):
        async def wait():
            while not predicate(): await asyncio.sleep(0.005)
        await asyncio.wait_for(wait(), 5)

    def scenario(self, fn):
        with (patch.object(run, 'run_one', side_effect=self.perform), patch.object(run, 'RESCAN_INTERVAL', 0.01),
              redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO())):
            return asyncio.run(fn())

    def test_four_modes_launch_together_and_repeat_2_fills_free_slot(self):
        jobs = self.jobs(repeats=2)
        a_first = jobs[:4]

        async def scenario():
            self.hold(jobs)
            task = asyncio.create_task(run.run_batch(self.pool_file(4), jobs, self.batch, -1))
            try:
                await self.until(lambda: len(self.started) == 4)
                self.assertEqual(self.started, [j.label for j in a_first])
                self.gates[a_first[0].label, 1].set()
                await self.until(lambda: len(self.started) >= 5)
                self.assertEqual(self.started[4], f'case-a/{MODES[0]}/repeat-2')
                self.assertTrue(all(not self.gates[j.label, 1].is_set() for j in a_first[1:]))
                self.release_all()
                stats = await asyncio.wait_for(task, 5)
                self.assertEqual((stats['planned'], stats['started'], stats['errors']), (16, 16, 0))
            finally:
                task.cancel()
                with suppress(asyncio.CancelledError): await task
        self.scenario(scenario)

    def test_live_rerun_of_active_case_overtakes_fresh_case(self):
        jobs = self.jobs()
        first = jobs[0]

        async def scenario():
            self.hold(jobs)
            task = asyncio.create_task(run.run_batch(self.pool_file(3), jobs, self.batch, -1))
            try:
                await self.until(lambda: len(self.started) == 3)
                self.gates[first.label, 1].set()
                await self.until(lambda: len(self.started) == 4 and (self.batch/first.label/run.FINISHED).exists())
                shutil.rmtree(self.batch/first.label)
                events = self.batch/'run-events.jsonl'
                await self.until(lambda: any(json.loads(line)['event'] == 'run.requeued'
                                            for line in events.read_text().splitlines()))
                self.gates[jobs[1].label, 1].set()
                await self.until(lambda: self.calls[first.label] == 2)
                self.assertEqual(self.started[4], first.label)
                self.release_all()
                stats = await asyncio.wait_for(task, 5)
                self.assertEqual((stats['planned'], stats['started'], stats['reruns'], stats['errors']), (8, 9, 1, 0))
            finally:
                task.cancel()
                with suppress(asyncio.CancelledError): await task
        self.scenario(scenario)

    def test_resume_prioritizes_siblings_of_completed_mode(self):
        jobs = self.jobs()
        done = jobs[4]
        repeat = self.batch/done.label; repeat.mkdir(parents=True)
        run.write_json(repeat/run.FINISHED, dict(status='finished', case_id=done.case_id,
                                               mode=done.mode['id'], repeat=done.repeat))

        async def scenario():
            self.hold(jobs)
            task = asyncio.create_task(run.run_batch(self.pool_file(1), jobs, self.batch, -1))
            try:
                await self.until(lambda: len(self.started) == 1)
                self.assertEqual(self.started[0], jobs[5].label)
                self.release_all()
                stats = await asyncio.wait_for(task, 5)
                self.assertEqual((stats['skipped'], stats['started'], stats['errors']), (1, 7, 0))
            finally:
                task.cancel()
                with suppress(asyncio.CancelledError): await task
        self.scenario(scenario)

    def test_resume_incomplete_case_prioritizes_other_modes_before_retry(self):
        jobs = self.jobs()
        old = jobs[4]
        repeat = self.batch/old.label; repeat.mkdir(parents=True)
        run.write_json(repeat/'result.json', dict(status='incomplete'))

        async def scenario():
            self.hold(jobs)
            task = asyncio.create_task(run.run_batch(self.pool_file(1), jobs, self.batch, -1))
            try:
                await self.until(lambda: len(self.started) == 1)
                self.assertEqual(self.started[0], jobs[5].label)
                self.release_all()
                stats = await asyncio.wait_for(task, 5)
                self.assertEqual((stats['started'], stats['errors']), (8, 0))
            finally:
                task.cancel()
                with suppress(asyncio.CancelledError): await task
        self.scenario(scenario)


if __name__ == '__main__':
    unittest.main()
