"""Verify CPU admission, actual start spacing, and live configuration edits."""

import asyncio
from contextlib import asynccontextmanager, redirect_stderr, redirect_stdout, suppress
import io
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from run_scripts.ablation import run


class CpuLaunchGateTest(unittest.TestCase):
    def exercise(self, loads, starts=1, on_sleep=None, limit=12, error=None):
        clock = SimpleNamespace(now=0)
        clock.time = lambda: clock.now
        pool = SimpleNamespace(max_cpu_load=limit, error=error)
        gate = run.CpuLaunchGate()
        checks, sleeps, launched = [], [], []
        values = iter(loads)

        def load():
            checks.append(clock.now)
            value = next(values)
            if isinstance(value, Exception):
                raise value
            return value, 0, 0

        async def sleep(delay):
            sleeps.append(delay)
            clock.now += delay
            if on_sleep:
                on_sleep(pool, clock)

        async def scenario():
            with (patch.object(run.asyncio,'get_running_loop',return_value=clock),
                  patch.object(run.asyncio,'sleep',side_effect=sleep),
                  patch.object(run.os,'getloadavg',side_effect=load)):
                for index in range(starts):
                    label = f'job-{index}'
                    gate.reserve(label)
                    self.assertFalse(gate.ready(12,clock.now))
                    await gate.wait_to_start(pool,label)
                    launched.append(clock.now)
                    self.assertEqual(gate.pending,set())
        with redirect_stdout(io.StringIO()),redirect_stderr(io.StringIO()):
            asyncio.run(scenario())
        return checks, sleeps, launched

    def test_load_limit_validation(self):
        for limit in [None,0,12,1.5]:
            self.assertEqual(run.read_cpu_load_limit({'max_cpu_load':limit}),limit)
        self.assertIsNone(run.read_cpu_load_limit({}))
        for limit in [True,False,-1,'12',float('nan'),float('inf')]:
            with self.assertRaisesRegex(run.RunError,'max_cpu_load'):
                run.read_cpu_load_limit({'max_cpu_load':limit})

    def test_percentages_convert_using_host_logical_cpu_count(self):
        with patch.object(run.os,'cpu_count',return_value=8):
            for configured, expected in [('0%',0),('80%',6.4),('100%',8),('25.5%',2.04),(' .5% ',.04)]:
                self.assertEqual(run.read_cpu_load_limit({'max_cpu_load':configured}),expected)
            for configured in ['-1%','101%','80%%','NaN%','%']:
                with self.assertRaisesRegex(run.RunError,'max_cpu_load'):
                    run.read_cpu_load_limit({'max_cpu_load':configured})
        with patch.object(run.os,'cpu_count',return_value=None):
            with self.assertRaisesRegex(run.RunError,'CPU count'):
                run.read_cpu_load_limit({'max_cpu_load':'80%'})

    def test_starts_are_five_minutes_apart(self):
        checks, sleeps, starts = self.exercise([1,1,1],starts=3)
        self.assertEqual(checks,[0,300,600])
        self.assertEqual(starts,[0,300,600])
        self.assertTrue(all(delay <= 30 for delay in sleeps))

    def test_equal_or_high_load_waits_five_minutes_before_rechecking(self):
        checks, _, starts = self.exercise([12,15,11])
        self.assertEqual(checks,[0,300,600])
        self.assertEqual(starts,[600])

    def test_config_updates_do_not_reset_check_deadline(self):
        def edit(pool,clock):
            pool.max_cpu_load = 20
        checks, _, starts = self.exercise([15,15],on_sleep=edit)
        self.assertEqual(checks,[0,300])
        self.assertEqual(starts,[300])

    def test_removing_limit_unblocks_at_next_config_wakeup(self):
        checks, _, starts = self.exercise([15],on_sleep=lambda pool,clock:setattr(pool,'max_cpu_load',None))
        self.assertEqual(checks,[0])
        self.assertEqual(starts,[30])

    def test_load_read_failure_waits_and_retries(self):
        checks, _, starts = self.exercise([OSError('load unavailable'),1])
        self.assertEqual(checks,[0,300])
        self.assertEqual(starts,[300])

    def test_invalid_config_pauses_without_busy_polling(self):
        checks, sleeps, starts = self.exercise([1],error='invalid config',
            on_sleep=lambda pool,clock:setattr(pool,'error',None))
        self.assertEqual(sleeps,[30])
        self.assertEqual(checks,[30])
        self.assertEqual(starts,[30])

    def test_no_limit_does_not_sample_load_or_wait(self):
        checks, sleeps, starts = self.exercise([],starts=3,limit=None)
        self.assertEqual((checks,sleeps,starts),([],[],[0,0,0]))


class CpuLaunchSchedulerTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.batch = self.root/'batch'; self.batch.mkdir()
        self.experiment = self.root/'experiment.json'
        self.homes = []
        for number in range(2):
            home = self.root/f'home-{number}'; home.mkdir(); (home/'auth.json').write_text('{}')
            self.homes.append(dict(id=f'home-{number}',home=str(home),concurrency=2))
        self.save(1)
        self.started = []
        self.loads = [.5]
        self.load_checks = []
        self.release = None

    def save(self, limit):
        run.write_json(self.experiment,dict(trae_homes=self.homes,max_cpu_load=limit))

    def jobs(self, count=4):
        return [run.Job('case',self.root/'case',dict(id=sorted(run.MODES)[0]),index+1) for index in range(count)]

    async def perform(self, job,repeat,lock):
        self.started.append((job,asyncio.get_running_loop().time()))
        if self.release is not None:
            await self.release.wait()
        run.write_json(repeat/run.FINISHED,dict(status='finished',case_id=job.case_id,
                       mode=job.mode['id'],repeat=job.repeat))
        return True

    def load(self):
        self.load_checks.append(asyncio.get_running_loop().time())
        return self.loads[0],0,0

    async def until(self, predicate):
        async def wait():
            while not predicate():
                await asyncio.sleep(.002)
        await asyncio.wait_for(wait(),3)

    def scenario(self, fn):
        with (patch.object(run,'run_one',side_effect=self.perform),patch.object(run,'CPU_LAUNCH_INTERVAL',.06),
              patch.object(run,'HOME_POOL_INTERVAL',.005),patch.object(run,'RESCAN_INTERVAL',.005),
              patch.object(run.os,'getloadavg',side_effect=self.load),
              redirect_stdout(io.StringIO()),redirect_stderr(io.StringIO())):
            asyncio.run(fn())

    def assert_spacing(self):
        times = [time for job,time in self.started]
        self.assertTrue(all(later-earlier >= .055 for earlier,later in zip(times,times[1:])),times)

    def test_spare_capacity_across_homes_starts_only_one_at_each_interval(self):
        async def scenario():
            self.release = asyncio.Event()
            task = asyncio.create_task(run.run_batch(self.experiment,self.jobs(),self.batch,-1))
            try:
                await self.until(lambda:len(self.started)==4)
                self.assert_spacing()
                self.assertEqual([job.trae_home['id'] for job,time in self.started],['home-0','home-1','home-0','home-1'])
                self.release.set()
                self.assertEqual((await asyncio.wait_for(task,3))['errors'],0)
            finally:
                task.cancel()
                with suppress(asyncio.CancelledError): await task
        self.scenario(scenario)

    def test_high_load_and_live_limit_changes_keep_five_minute_checks(self):
        self.loads[0] = 2
        async def scenario():
            task = asyncio.create_task(run.run_batch(self.experiment,self.jobs(2),self.batch,-1))
            try:
                await self.until(lambda:len(self.load_checks)==1)
                self.assertEqual(self.started,[])
                self.save(3)
                await asyncio.sleep(.02)
                self.assertEqual(self.started,[])
                self.assertEqual(len(self.load_checks),1)
                self.assertEqual((await asyncio.wait_for(task,3))['started'],2)
                self.assert_spacing()
                self.assertGreaterEqual(self.load_checks[1]-self.load_checks[0],.055)
            finally:
                task.cancel()
                with suppress(asyncio.CancelledError): await task
        self.scenario(scenario)

    def test_removing_limit_restores_immediate_dispatch(self):
        self.loads[0] = 2
        async def scenario():
            task = asyncio.create_task(run.run_batch(self.experiment,self.jobs(),self.batch,-1))
            try:
                await self.until(lambda:len(self.load_checks)==1)
                self.assertEqual(self.started,[])
                self.save(None)
                self.assertEqual((await asyncio.wait_for(task,3))['started'],4)
                self.assertEqual(len(self.started),4)
                self.assertEqual(len(self.load_checks),1)
            finally:
                task.cancel()
                with suppress(asyncio.CancelledError): await task
        self.scenario(scenario)

    def test_execution_lock_delay_does_not_accumulate_simultaneous_starts(self):
        async def scenario():
            blocked = asyncio.Event()
            entered = asyncio.Event()
            original = run.execution_lock
            @asynccontextmanager
            async def lock(batch,label,fd):
                if label.endswith('repeat-1'):
                    entered.set()
                    await blocked.wait()
                async with original(batch,label,fd) as lease:
                    yield lease
            with patch.object(run,'execution_lock',side_effect=lock):
                task = asyncio.create_task(run.run_batch(self.experiment,self.jobs(2),self.batch,-1))
                try:
                    await entered.wait()
                    await asyncio.sleep(.09)
                    self.assertEqual(self.started,[])
                    self.assertEqual(self.load_checks,[])
                    blocked.set()
                    await asyncio.wait_for(task,3)
                    self.assert_spacing()
                finally:
                    task.cancel()
                    with suppress(asyncio.CancelledError): await task
        self.scenario(scenario)

    def test_invalid_live_threshold_pauses_and_corrected_config_recovers(self):
        pool = run.HomePool(self.experiment)
        self.save('invalid')
        with redirect_stderr(io.StringIO()),redirect_stdout(io.StringIO()):
            pool.refresh()
            self.assertIsNone(pool.available())
            self.save(2)
            pool.refresh()
        self.assertEqual(pool.max_cpu_load,2)
        self.assertIsNotNone(pool.available())

    def test_percentage_thresholds_refresh_and_control_actual_starts(self):
        self.save('25%')
        self.loads[0] = 3
        async def scenario():
            with patch.object(run.os,'cpu_count',return_value=8):
                task = asyncio.create_task(run.run_batch(self.experiment,self.jobs(2),self.batch,-1))
                try:
                    await self.until(lambda:len(self.load_checks)==1)
                    self.assertEqual(self.started,[])
                    self.save('50%')
                    await asyncio.sleep(.02)
                    self.assertEqual(self.started,[])
                    self.assertEqual((await asyncio.wait_for(task,3))['started'],2)
                    self.assert_spacing()
                    self.assertGreaterEqual(self.load_checks[1]-self.load_checks[0],.055)
                finally:
                    task.cancel()
                    with suppress(asyncio.CancelledError): await task
        self.scenario(scenario)


if __name__ == '__main__':
    unittest.main()
