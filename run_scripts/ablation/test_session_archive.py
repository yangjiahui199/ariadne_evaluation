"""Verify selective session archiving from a shared TRAE home."""

import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from run_scripts.ablation import run


class SessionArchiveTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.home = self.root/'home'; self.home.mkdir()
        self.auth = self.home/'auth.json'; self.auth.write_text('original-credential')
        self.runtime = self.root/'runtime'; self.runtime.mkdir()
        self.workspace = self.root/'workspace'; self.workspace.mkdir()
        self.evidence = self.root/'evidences'; (self.evidence/'commands').mkdir(parents=True)

    def rollout(self, sid, parent=None, filename=None):
        path = self.home/'sessions/2026/11/26'/(filename or f'rollout-{sid}.jsonl')
        path.parent.mkdir(parents=True,exist_ok=True)
        source = {'subagent':{'thread_spawn':{'parent_thread_id':parent}}} if parent else 'exec'
        path.write_text(json.dumps({'type':'session_meta','payload':{'id':sid,'source':source,
                                   'cwd':str(self.workspace)}})+'\n')
        return path

    def state(self, paths, edges=()):
        connection = sqlite3.connect(self.home/'state_5.sqlite')
        connection.execute('create table threads(id text primary key,rollout_path text)')
        connection.execute('create table thread_spawn_edges(parent_thread_id text,child_thread_id text)')
        connection.executemany('insert into threads values(?,?)',[(sid,str(path)) for sid,path in paths.items()])
        connection.executemany('insert into thread_spawn_edges values(?,?)',edges)
        connection.commit(); connection.close()

    def roots(self, *ids):
        (self.evidence/'commands/turn-01.stdout').write_text(''.join(
            json.dumps({'type':'thread.started','thread_id':sid})+'\n' for sid in ids))

    def archived(self):
        run.archive_evidence(self.runtime,self.workspace,self.evidence,self.home)
        return run.obj(self.evidence/'trae/session-index.json')

    def test_only_owned_threads_descendants_and_companions_are_archived(self):
        paths = {sid:self.rollout(sid,parent,filename) for sid,parent,filename in [
            ('main',None,'physical-main.jsonl'),('child','main','physical-child.jsonl'),
            ('grandchild','child','physical-grandchild.jsonl'),('foreign',None,None)]}
        self.state(paths,[('main','child'),('child','grandchild')])
        side = paths['main'].with_suffix('.artifacts'); side.mkdir()
        (side/'tool-result.txt').write_text('owned tool output')
        foreign = paths['foreign'].with_suffix('.artifacts'); foreign.mkdir()
        (foreign/'foreign.txt').write_text('other run')
        self.roots('main')
        index = self.archived()
        self.assertEqual({row['session_id'] for row in index['sessions']},{'main','child','grandchild'})
        self.assertEqual(index['coverage'],'complete')
        self.assertEqual((self.evidence/'trae/sessions'/side.relative_to(self.home/'sessions')/'tool-result.txt').read_text(),
                         'owned tool output')
        self.assertFalse((self.evidence/'trae/sessions'/paths['foreign'].relative_to(self.home/'sessions')).exists())
        self.assertTrue(all(path.is_file() for path in paths.values()))
        self.assertEqual(self.auth.read_text(),'original-credential')

    def test_metadata_lineage_fallback_works_without_a_state_database(self):
        for sid,parent in [('main',None),('child','main'),('grandchild','child'),('foreign',None)]:
            self.rollout(sid,parent)
        self.roots('main')
        self.assertEqual({row['session_id'] for row in self.archived()['sessions']},{'main','child','grandchild'})

    def test_ariadne_ai_and_handler_threads_and_codeflow_threads_are_discovered(self):
        ids = ['objective-ai','handler','code-node']
        paths = {sid:self.rollout(sid) for sid in ids+['foreign']}
        self.state(paths)
        ari = self.runtime/'ariadne/sessions/session-one'; ari.mkdir(parents=True)
        run.write_json(ari/'session.json',{'objective':{'agent_session_id':'objective-ai'}})
        run.write_json(ari/'raw-result.json',{'coding_agent':'traex','session_id':'handler'})
        run.write_json(ari/'execution_manifest.json',{'coding_agent':'traex','session_id':'session-one'})
        trace = self.workspace/'artifacts/dev-flow/code-flow/run-1'; trace.mkdir(parents=True)
        (trace/'events.jsonl').write_text(json.dumps({'type':'thread.started','thread_id':'code-node'})+'\n')
        (self.evidence/'commands/turn-01.stdout').write_text('Logs: '+str(trace)+'\n')
        index = self.archived()
        self.assertEqual({row['session_id'] for row in index['sessions']},set(ids))
        self.assertNotIn('session-one',index['root_session_ids'])
        self.assertEqual(index['missing_session_ids'],[])

    def test_foreign_trace_outside_workspace_and_state_path_outside_home_are_excluded(self):
        external = self.root/'external'; external.mkdir()
        (external/'events.jsonl').write_text(json.dumps({'type':'thread.started','thread_id':'foreign'})+'\n')
        (self.evidence/'commands/turn-01.stdout').write_text('Logs: '+str(external)+'\n')
        self.assertEqual(self.archived()['root_session_ids'],[])
        outside = external/'rollout-escaped.jsonl'
        outside.write_text(json.dumps({'type':'session_meta','payload':{'id':'escaped'}})+'\n')
        self.state({'escaped':outside})
        self.roots('escaped')
        index = self.archived()
        self.assertEqual(index['sessions'],[])
        self.assertEqual(index['missing_session_ids'],['escaped'])
        self.assertEqual(index['coverage'],'unknown')

    def test_threads_from_another_run_in_the_same_directory_are_not_selected_by_cwd(self):
        self.rollout('main'); self.rollout('foreign')
        self.roots('main')
        self.assertEqual({row['session_id'] for row in self.archived()['sessions']},{'main'})

    def test_malformed_identifiers_in_runtime_records_are_ignored(self):
        self.assertEqual(run.thread_ids({'type':'thread.started','thread_id':[],
                                       'agent_session_id':{'invalid':'object'}}),set())


if __name__ == '__main__':
    unittest.main()
