"""Exercise home capacity and live experiment edits without model calls."""

import asyncio
from contextlib import redirect_stderr, redirect_stdout, suppress
import io
import importlib
import json
from pathlib import Path
import tempfile
import subprocess
import sys
import unittest
from unittest.mock import patch

from run_scripts.ablation import run


class HomePoolTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.experiment = self.root/'experiment.json'
        self.batch = self.root/'batch'; self.batch.mkdir()
        self.homes = []
        for index in range(2):
            home = self.root/f'home-{index}'; home.mkdir()
            (home/'auth.json').write_text(json.dumps({'auth_mode':'trae','trae':{'user_id':f'user-{index}'}}))
            self.homes.append(dict(id=f'home-{index}', home=str(home), concurrency=1))
        self.save(self.homes)
        self.started, self.gates = [], {}

    def save(self, homes):
        run.write_json(self.experiment, {'trae_homes':homes})

    async def until(self, predicate):
        async def wait():
            while not predicate():
                await asyncio.sleep(.005)
        await asyncio.wait_for(wait(), 5)

    def jobs(self, count=8):
        mode = sorted(run.MODES)[0]
        return [run.Job('case', self.root/'case', {'id':mode}, index+1) for index in range(count)]

    async def perform(self, job, repeat, _lock):
        self.started.append(job)
        gate = self.gates.setdefault(job.label, asyncio.Event())
        await gate.wait()
        run.write_json(repeat/run.FINISHED, dict(status='finished',case_id=job.case_id,
                       mode=job.mode['id'],repeat=job.repeat))
        return True

    def release(self, job):
        self.gates[job.label].set()

    async def finish(self, task, count):
        while len(self.started) < count:
            for gate in self.gates.values():
                gate.set()
            await asyncio.sleep(.005)
        for gate in self.gates.values():
            gate.set()
        return await asyncio.wait_for(task, 5)

    def scenario(self, fn):
        with (patch.object(run, 'run_one', side_effect=self.perform),
              patch.object(run, 'RESCAN_INTERVAL', .02), patch.object(run, 'HOME_POOL_INTERVAL', .02),
              redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO())):
            asyncio.run(fn())

    def test_validation_rejects_global_limit_and_duplicate_home_alias(self):
        with self.assertRaisesRegex(run.RunError, 'remove global concurrency'):
            run.read_home_pool({'trae_homes':self.homes,'concurrency':50})
        alias = self.root/'alias'; alias.symlink_to(self.homes[0]['home'], target_is_directory=True)
        with self.assertRaisesRegex(run.RunError, 'duplicate home'):
            run.read_home_pool({'trae_homes':[self.homes[0],dict(id='alias',home=str(alias),concurrency=1)]})
        for limit in [-1, True, 1.5]:
            with self.assertRaises(run.RunError):
                run.read_home_pool({'trae_homes':[dict(self.homes[0],concurrency=limit)]})

    def test_missing_auth_is_rejected_instead_of_falling_back_to_another_account(self):
        home = self.root/'empty'; home.mkdir()
        with self.assertRaisesRegex(run.RunError, 'no auth.json'):
            run.read_home_pool({'trae_homes':[dict(id='empty',home=str(home),concurrency=1)]})

    def test_disabled_homes_are_filtered_and_flag_must_be_boolean(self):
        disabled = dict(self.homes[0], disabled=True)
        (Path(disabled['home'])/'auth.json').unlink()
        self.assertEqual(run.read_home_pool({'trae_homes':[disabled,self.homes[1]]}), [self.homes[1]])
        for value in ['true', 1, None]:
            with self.assertRaisesRegex(run.RunError, 'disabled must be boolean'):
                run.read_home_pool({'trae_homes':[dict(self.homes[1],disabled=value)]})

    def test_disable_persists_latest_config_and_manual_clear_restores_home(self):
        pool = run.HomePool(self.experiment)
        pool.reserve('active',self.homes[0])
        config = {'description':'manual edit','trae_homes':[dict(self.homes[0],id='renamed',concurrency=3),
                                                         self.homes[1]]}
        run.write_json(self.experiment,config)
        self.assertTrue(pool.disable(self.homes[0]))
        expected = dict(config['trae_homes'][0],disabled=True)
        self.assertEqual(run.obj(self.experiment),dict(config,trae_homes=[expected,self.homes[1]]))
        self.assertEqual(pool.homes,[self.homes[1]])
        self.assertEqual(pool.held['active'],self.homes[0])
        self.assertEqual(run.HomePool(self.experiment).homes,[self.homes[1]])
        pool.refresh()
        self.assertEqual(pool.homes,[self.homes[1]])
        for flag in [False, None]:
            row = dict(expected)
            if flag is None:
                row.pop('disabled')
            else:
                row['disabled'] = flag
            self.save([row])
            pool.refresh()
            self.assertEqual(pool.available()['id'],'renamed')

    def test_failed_save_keeps_home_disabled_and_refresh_retries(self):
        pool = run.HomePool(self.experiment)
        with patch.object(run,'write_json',side_effect=OSError('cannot save')):
            self.assertFalse(pool.disable(self.homes[0]))
            self.assertEqual(pool.available(),self.homes[1])
            pool.refresh()
            self.assertIsNone(pool.available())
        pool.refresh()
        self.assertTrue(run.obj(self.experiment)['trae_homes'][0]['disabled'])
        self.assertEqual(pool.homes,[self.homes[1]])

    def test_two_pools_persist_disables_without_overwriting_each_other(self):
        first = run.HomePool(self.experiment)
        second = run.HomePool(self.experiment)
        first.disable(self.homes[0])
        second.disable(self.homes[1])
        first.refresh()
        self.assertEqual(first.homes,[])
        self.assertTrue(all(home['disabled'] for home in run.obj(self.experiment)['trae_homes']))

    def failure(self, kind='trae', **extra):
        repeat = self.root/'failed'; repeat.mkdir(exist_ok=True)
        (repeat/'evidences/commands').mkdir(parents=True,exist_ok=True)
        call = dict(kind=kind,name='turn-02',status='failed',exit_code=1,
                    stdout='evidences/commands/turn-02.stdout',previous_records=[],**extra)
        run.write_json(repeat/'result.json',dict(status='finished_with_errors',errors=['message 2: failed'],model_call=call))
        return repeat, repeat/call['stdout']

    def test_current_terminal_limit_and_missing_terminal_stderr_are_detected(self):
        repeat, stdout = self.failure()
        for error in ['Too many request','HTTP status code: 429','RESOURCE_EXHAUSTED','请求过多']:
            stdout.write_text(json.dumps({'type':'turn.failed','error':{'message':error}}))
            self.assertEqual(run.home_restriction_failure(repeat)['evidence'],str(stdout.relative_to(repeat)))
        stdout.write_text('')
        stdout.with_suffix('.stderr').write_text('insufficient_quota\n\n')
        self.assertIsNotNone(run.home_restriction_failure(repeat))

    def test_prior_turns_and_setup_errors_are_not_used(self):
        repeat, stdout = self.failure()
        (stdout.parent/'turn-01.stdout').write_text(json.dumps({'type':'turn.failed','error':{'message':'Too many requests'}}))
        (stdout.parent/'setup-1.stderr').write_text('HTTP 429')
        run.write_json(repeat/'evidences/session.json',{'error':'Too many requests'})
        stdout.write_text(json.dumps({'type':'turn.failed','error':{'message':'compiler failed'}}))
        self.assertIsNone(run.home_restriction_failure(repeat))
        run.write_json(repeat/'result.json',{'errors':['setup failed: HTTP 429'],'model_call':None})
        self.assertIsNone(run.home_restriction_failure(repeat))

    def test_final_terminal_overrides_recovered_errors_in_same_invocation(self):
        repeat, stdout = self.failure()
        for terminal in [dict(type='turn.completed'),dict(type='turn.failed',error={'message':'compilation failed'})]:
            stdout.write_text('\n'.join(json.dumps(record) for record in [
                {'type':'error','message':'Too many requests; retrying'},terminal]))
            stdout.with_suffix('.stderr').write_text('Retrying after HTTP 429\n')
            self.assertIsNone(run.home_restriction_failure(repeat))

    def test_ariadne_only_uses_latest_new_model_result(self):
        repeat, stdout = self.failure('ariadne')
        stdout.write_text('{}')
        old = repeat/'.runtime/ariadne/sessions/id/attempts/old/attempt.json'; old.parent.mkdir(parents=True)
        run.write_json(old,dict(started_at='2026-01-01T00:00:00Z',handler_result={'status':'error','error':{'message':'Too many requests'}}))
        config = run.obj(repeat/'result.json')
        config['model_call']['previous_records'] = run.model_record_paths(repeat/'.runtime')
        run.write_json(repeat/'result.json',config)
        self.assertIsNone(run.home_restriction_failure(repeat))
        current = old.parents[1]/'current/attempt.json'; current.parent.mkdir()
        run.write_json(current,dict(started_at='2026-01-01T00:01:00Z',handler_result={'status':'error','error':{'message':'quota exhausted'}}))
        self.assertEqual(run.home_restriction_failure(repeat)['evidence'],str(current.relative_to(repeat)))
        later = old.parents[1]/'later/attempt.json'; later.parent.mkdir()
        for handler in [{'status':'success'},{'status':'error','error':{'message':'compilation failed'}}]:
            run.write_json(later,dict(started_at='2026-01-01T00:02:00Z',handler_result=handler))
            self.assertIsNone(run.home_restriction_failure(repeat))

    def test_ariadne_final_handler_terminal_overrides_retry_stderr(self):
        repeat, stdout = self.failure('ariadne'); stdout.write_text('{}')
        attempt = repeat/'.runtime/ariadne/sessions/id/attempts/current/attempt.json'; attempt.parent.mkdir(parents=True)
        logs = attempt.parent/'stdout.jsonl'
        run.write_json(attempt,dict(started_at='2026-01-01T00:00:00Z',
            handler_result={'status':'error','error':{'message':'Retrying after HTTP 429'}},
            artifact_refs=[{'name':'stdout','value':'attempts/current/stdout.jsonl'}]))
        logs.write_text(json.dumps({'type':'turn.failed','error':{'message':'compilation failed'}}))
        self.assertIsNone(run.home_restriction_failure(repeat))
        logs.write_text(json.dumps({'type':'turn.failed','error':{'message':'Too many requests'}}))
        self.assertIsNotNone(run.home_restriction_failure(repeat))

    def test_current_ariadne_ai_response_is_detected(self):
        repeat, stdout = self.failure('ariadne'); stdout.write_text('{}')
        call = repeat/'.runtime/ariadne/sessions/id/routing_traces/current/calls/000/call.json'
        call.parent.mkdir(parents=True)
        run.write_json(call,{'started_at':'2026-01-01T00:00:00Z'})
        response = call.with_name('response.json')
        for status, terminal, expected in [('failed','turn.failed',True),('success','turn.completed',False)]:
            run.write_json(response,dict(status=status,stdout=json.dumps({'type':terminal,'error':{'message':'Too many requests'}})))
            self.assertEqual(run.home_restriction_failure(repeat) is not None,expected)

    def test_codeflow_only_uses_current_trace_last_started_node(self):
        repeat, stdout = self.failure('codeflow')
        trace = repeat/'workspace/artifacts/dev-flow/code-flow/current'
        for node in ['first','last']:
            (trace/node).mkdir(parents=True)
        (trace/'first/events.jsonl').write_text(json.dumps({'type':'turn.failed','error':{'message':'HTTP 429'}}))
        stdout.write_text(f'Logs: {trace}\n[start] first\n[done]  first\n[start] last\n')
        last = trace/'last/events.jsonl'
        last.write_text(json.dumps({'type':'turn.failed','error':{'message':'compilation failed'}}))
        self.assertIsNone(run.home_restriction_failure(repeat))
        last.write_text(json.dumps({'type':'turn.failed','error':{'message':'Too many requests'}}))
        self.assertEqual(run.home_restriction_failure(repeat)['evidence'],str(last.relative_to(repeat)))

    def test_run_one_tracks_only_the_final_turn_model_invocation(self):
        case = self.root/'case'; (case/'setup').mkdir(parents=True); (case/'evaluation').mkdir()
        run.write_json(case/'case.json',dict(
            messages=[dict(order=number,type='text',task='request') for number in [1,2]],
            setups=[dict(order=1,type='directory',operate='copy_as_workdir',path='setup')],
            evaluation={'scoring':'evaluation/scoring.json'}))
        run.write_json(case/'evaluation/scoring.json',{'deliveries':[]})
        adapter_module = importlib.import_module('adapters' if run.__name__ == 'run' else 'run_scripts.ablation.adapters')
        outcome = ['compilation failed']

        async def command(argv,cwd,env,logs,*args):
            logs.parent.mkdir(parents=True,exist_ok=True)
            output = logs.with_suffix('.stdout')
            if logs.name == 'turn-01':
                output.write_text(json.dumps({'type':'error','message':'Too many requests'})+'\n'+
                                  json.dumps({'type':'turn.completed'}))
                return 0, output
            run.write_json(output,{'result':{'status':'failed','error':{'message':outcome[0]}}})
            return 1, output

        def factory(mode,workspace,evidence,runtime,call,**kwargs):
            class Adapter:
                async def start(self):
                    pass
                async def send(self,number,text,**kwargs):
                    code, _ = await call([],f'turn-{number:02d}')
                    return dict(status='success' if code == 0 else 'failed',turn_ended_at=run.utc())
            return Adapter()

        job = run.Job('case',case,dict(id=sorted(run.MODES)[0],git_baseline=False),1,self.homes[0])
        with (patch.object(run,'command',side_effect=command),patch.object(adapter_module,'make_adapter',side_effect=factory),
              patch.object(run,'install_mode',return_value={}),patch.object(run,'archive_evidence'),
              redirect_stdout(io.StringIO())):
            for index, error in enumerate(['compilation failed','Too many requests']):
                outcome[0] = error
                repeat = self.root/f'repeat-{index}'; repeat.mkdir()
                self.assertFalse(asyncio.run(run.run_one(job,repeat,-1)))
                call = run.obj(repeat/'result.json')['model_call']
                self.assertEqual((call['name'],call['status'],call['exit_code']),('turn-02','failed',1))
                self.assertEqual(run.home_restriction_failure(repeat) is not None,index == 1)

    def test_prompt_and_successful_responses_do_not_count_as_restriction_errors(self):
        repeat, path = self.failure()
        path.write_text('\n'.join(json.dumps(record) for record in [
            {'type':'item.completed','item':{'text':'Handle too many requests and rate limits'}},
            {'type':'turn.completed','response':'HTTP 429'},
            {'status':'failed','error':'compilation failed','prompt':'Too many requests'},
        ]))
        self.assertIsNone(run.home_restriction_failure(repeat))

    def test_failed_run_disables_home_before_dispatch_and_manual_edit_restores_it(self):
        self.save([self.homes[0]])
        original = self.perform

        async def perform(job,repeat,lock):
            await original(job,repeat,lock)
            if job.repeat == 1:
                logs = repeat/'evidences/commands'; logs.mkdir(parents=True)
                (logs/'turn-01.stderr').write_text('Too many requests\n')
                (logs/'turn-01.stdout').write_text('')
                run.write_json(repeat/'result.json',dict(model_call=dict(kind='trae',name='turn-01',status='failed',
                               stdout='evidences/commands/turn-01.stdout')))
                return False
            return True

        async def scenario():
            with patch.object(run,'run_one',side_effect=perform):
                task = asyncio.create_task(run.run_batch(self.experiment,self.jobs(3),self.batch,-1))
                try:
                    await self.until(lambda:len(self.started)==1)
                    self.release(self.started[0])
                    await self.until(lambda:run.obj(self.experiment)['trae_homes'][0].get('disabled'))
                    await asyncio.sleep(.06)
                    self.assertEqual(len(self.started),1)
                    events = list(run.json_records(self.batch/'run-events.jsonl'))
                    disabled = [row for row in events if row['event']=='home.disabled']
                    self.assertEqual(len(disabled),1)
                    self.assertEqual(disabled[0]['evidence'],'evidences/commands/turn-01.stderr')
                    self.assertTrue(disabled[0]['persisted'])
                    self.save([dict(self.homes[0],disabled=False)])
                    await self.until(lambda:len(self.started)==2)
                    self.assertEqual((await self.finish(task,3))['errors'],1)
                finally:
                    task.cancel()
                    with suppress(asyncio.CancelledError): await task
        self.scenario(scenario)

    def test_successful_run_with_recovered_limit_does_not_disable_home(self):
        self.save([self.homes[0]])
        original = self.perform

        async def perform(job,repeat,lock):
            result = await original(job,repeat,lock)
            logs = repeat/'evidences/commands'; logs.mkdir(parents=True)
            (logs/'turn-01.stderr').write_text('Retrying after too many requests\n')
            return result

        async def scenario():
            with patch.object(run,'run_one',side_effect=perform):
                task = asyncio.create_task(run.run_batch(self.experiment,self.jobs(2),self.batch,-1))
                await self.finish(task,2)
                self.assertNotIn('disabled',run.obj(self.experiment)['trae_homes'][0])
        self.scenario(scenario)

    def test_each_home_limits_running_jobs_and_free_home_dispatches_next_case_priority(self):
        homes = [dict(self.homes[0],concurrency=1),dict(self.homes[1],concurrency=2)]
        self.save(homes)
        async def scenario():
            task = asyncio.create_task(run.run_batch(self.experiment,self.jobs(),self.batch,-1))
            try:
                await self.until(lambda:len(self.started)==3)
                self.assertEqual([j.trae_home['id'] for j in self.started], ['home-0','home-1','home-1'])
                self.release(self.started[1])
                await self.until(lambda:len(self.started)==4)
                self.assertEqual(self.started[3].trae_home['id'],'home-1')
                self.assertEqual(self.started[3].repeat,4)
                self.assertEqual((await self.finish(task,8))['errors'],0)
            finally:
                task.cancel()
                with suppress(asyncio.CancelledError): await task
        self.scenario(scenario)

    def test_zero_capacity_waits_and_file_change_adds_capacity(self):
        self.save([dict(self.homes[0],concurrency=0)])
        async def scenario():
            task = asyncio.create_task(run.run_batch(self.experiment,self.jobs(3),self.batch,-1))
            try:
                await asyncio.sleep(.06)
                self.assertEqual(self.started,[])
                self.save([dict(self.homes[0],concurrency=2)])
                await self.until(lambda:len(self.started)==2)
                self.assertEqual((await self.finish(task,3))['started'],3)
            finally:
                task.cancel()
                with suppress(asyncio.CancelledError): await task
        self.scenario(scenario)

    def test_reduction_drains_existing_jobs_before_new_dispatch(self):
        self.save([dict(self.homes[0],concurrency=3)])
        async def scenario():
            task = asyncio.create_task(run.run_batch(self.experiment,self.jobs(5),self.batch,-1))
            try:
                await self.until(lambda:len(self.started)==3)
                original = list(self.started)
                self.save([dict(self.homes[0],concurrency=1)])
                await asyncio.sleep(.06)
                for job in original[:2]:
                    self.release(job)
                await asyncio.sleep(.06)
                self.assertEqual(len(self.started),3)
                self.assertFalse(self.gates[original[2].label].is_set())
                self.release(original[2])
                await self.until(lambda:len(self.started)==4)
                await self.finish(task,5)
            finally:
                task.cancel()
                with suppress(asyncio.CancelledError): await task
        self.scenario(scenario)

    def test_removed_home_stays_on_existing_job_and_added_home_accepts_new_job(self):
        self.save([self.homes[0]])
        async def scenario():
            task = asyncio.create_task(run.run_batch(self.experiment,self.jobs(3),self.batch,-1))
            try:
                await self.until(lambda:len(self.started)==1)
                first = self.started[0]
                self.save([self.homes[1]])
                await self.until(lambda:len(self.started)==2)
                self.assertEqual(first.trae_home,self.homes[0])
                self.assertEqual(self.started[1].trae_home,self.homes[1])
                self.assertFalse(self.gates[first.label].is_set())
                await self.finish(task,3)
            finally:
                task.cancel()
                with suppress(asyncio.CancelledError): await task
        self.scenario(scenario)

    def test_invalid_live_config_pauses_dispatch_until_corrected(self):
        self.save([self.homes[0]])
        async def scenario():
            task = asyncio.create_task(run.run_batch(self.experiment,self.jobs(2),self.batch,-1))
            try:
                await self.until(lambda:len(self.started)==1)
                self.experiment.write_text('{')
                await asyncio.sleep(.06)
                self.release(self.started[0])
                await asyncio.sleep(.06)
                self.assertEqual(len(self.started),1)
                self.save([self.homes[1]])
                await self.until(lambda:len(self.started)==2)
                self.assertEqual(self.started[1].trae_home,self.homes[1])
                await self.finish(task,2)
            finally:
                task.cancel()
                with suppress(asyncio.CancelledError): await task
        self.scenario(scenario)

    def test_readded_same_directory_with_new_id_counts_old_reservations(self):
        pool = run.HomePool(self.experiment)
        pool.reserve('job',self.homes[0])
        self.save([dict(self.homes[0],id='renamed')])
        pool.refresh()
        self.assertIsNone(pool.available())
        pool.release('job')
        self.assertEqual(pool.available()['id'],'renamed')

    def test_empty_pool_is_valid_and_can_be_hot_enabled(self):
        self.assertEqual(run.read_home_pool({'trae_homes':[]}),[])
        pool = run.HomePool(self.experiment)
        self.save([])
        pool.refresh()
        self.assertIsNone(pool.available())
        self.save([self.homes[1]])
        pool.refresh()
        self.assertEqual(pool.available(),self.homes[1])

    def test_assigned_home_is_used_directly_and_auth_updates_are_visible(self):
        runtime = self.root/'runtime'; runtime.mkdir()
        with patch.dict('os.environ',{'TRAECLI_HOME':'/wrong','TRAECLI_BYTECLOUD_JWT':'wrong-jwt'}):
            env = run.model_env(runtime,self.homes[1])
        auth = Path(env['TRAECLI_HOME'])/'auth.json'
        self.assertEqual(json.loads(auth.read_text())['trae']['user_id'],'user-1')
        self.assertNotIn('TRAECLI_BYTECLOUD_JWT',env)
        self.assertEqual(env['TRAECLI_HOME'],self.homes[1]['home'])
        self.assertFalse((runtime/'trae-cli').exists())
        auth.write_text(json.dumps({'trae':{'user_id':'updated-user'}}))
        child = subprocess.run([sys.executable,'-c',
            'import os,json;from pathlib import Path;print(json.loads((Path(os.environ["TRAECLI_HOME"])/"auth.json").read_text())["trae"]["user_id"])'],
            env=env,capture_output=True,text=True,check=True)
        self.assertEqual(child.stdout.strip(),'updated-user')

    def test_capacity_is_held_until_owned_child_cleanup_finishes(self):
        self.save([self.homes[0]])
        child_running = [True]
        original = self.perform

        async def perform(job, repeat, lock):
            if job.repeat == 1:
                run.CURRENT_JOB.get().child = {'probe_child':True}
            return await original(job,repeat,lock)

        async def scenario():
            with (patch.object(run,'run_one',side_effect=perform),
                  patch.object(run,'alive',side_effect=lambda owner:child_running[0]),
                  patch.object(run,'group_alive',return_value=False)):
                task = asyncio.create_task(run.run_batch(self.experiment,self.jobs(2),self.batch,-1))
                try:
                    await self.until(lambda:len(self.started)==1)
                    self.release(self.started[0])
                    await asyncio.sleep(.06)
                    self.assertEqual(len(self.started),1)
                    child_running[0] = False
                    await self.until(lambda:len(self.started)==2)
                    await self.finish(task,2)
                finally:
                    task.cancel()
                    with suppress(asyncio.CancelledError): await task
        self.scenario(scenario)


if __name__ == '__main__':
    unittest.main()
