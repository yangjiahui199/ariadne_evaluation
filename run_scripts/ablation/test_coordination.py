"""Verify stage and per-execution leases survive subprocess ownership."""

import asyncio
import fcntl
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from run_scripts.ablation import run


class CoordinationTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.batch = Path(self.temp.name)

    def test_roles_can_overlap_but_each_role_has_one_owner(self):
        with run.batch_lock(self.batch, 'run'), run.batch_lock(self.batch, 'collect'), run.batch_lock(self.batch, 'score'):
            for role in ['run', 'collect', 'score']:
                self.assertTrue(run.role_running(self.batch, role))
                with self.assertRaises(run.BatchBusy):
                    with run.batch_lock(self.batch, role):
                        pass

    def test_per_run_lease_serializes_roles_and_survives_deleted_run(self):
        async def scenario():
            with run.batch_lock(self.batch, 'collect') as collect, run.batch_lock(self.batch, 'score') as score:
                async with run.execution_lock(self.batch, 'case/ariadne_full/repeat-2', collect):
                    entered = asyncio.Event()

                    async def acquire():
                        async with run.execution_lock(self.batch, 'case/ariadne_full/repeat-2', score):
                            entered.set()

                    waiter = asyncio.create_task(acquire())
                    await asyncio.sleep(0.02)
                    self.assertFalse(entered.is_set())
                    async with run.execution_lock(self.batch, 'case/ariadne_full/repeat-1', score):
                        pass
                await asyncio.wait_for(waiter, 2)
                self.assertTrue(entered.is_set())
        asyncio.run(scenario())

    def test_inherited_leases_block_replacement_coordinators(self):
        async def scenario():
            with run.batch_lock(self.batch, 'collect') as handles:
                async with run.execution_lock(self.batch, 'case/ariadne_skill_only/repeat-1', handles) as lease:
                    child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(0.3)'], pass_fds=lease)
            try:
                self.assertTrue(run.role_running(self.batch, 'collect'))
                with self.assertRaises(run.BatchBusy):
                    with run.batch_lock(self.batch, 'collect'):
                        pass
                with (self.batch/'.batch.lock').open('a') as legacy:
                    with self.assertRaises(BlockingIOError):
                        fcntl.flock(legacy, fcntl.LOCK_EX | fcntl.LOCK_NB)
                child.wait(timeout=2)
                self.assertFalse(run.role_running(self.batch, 'collect'))
            finally:
                if child.poll() is None:
                    child.kill()
                    child.wait()
        asyncio.run(scenario())


if __name__ == '__main__':
    unittest.main()
