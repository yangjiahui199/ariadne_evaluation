import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdir, writeFile, rm, symlink } from 'node:fs/promises';
import path from 'node:path';
import { cli, fixture, createArgs, fastConfig, writeConfig } from './helpers.js';

test('doctor checks complete task records without reading project settings without exposing planned outcomes', async t => {
  const root = await fixture(t);
  assert.equal((await cli(root, ['doctor'])).data.valid, true);
  await writeConfig(root, fastConfig());
  await mkdir(path.join(root, '.dev_sim/scenarios'), { recursive: true });
  await writeFile(path.join(root, '.dev_sim/scenarios/failure.json'), JSON.stringify(fastConfig(1)));
  await cli(root, createArgs('compile'));
  await cli(root, createArgs('ab'));
  await writeFile(path.join(root, '.dev_sim/config.json'), '{');
  const audit = await cli(root, ['doctor']);
  assert.equal(audit.code, 0, audit.stderr);
  assert.equal(Object.hasOwn(audit.data, 'config_files_checked'), false);
  assert.equal(audit.data.task_count, 2);
  assert.equal(audit.data.json_files_checked, 4);
  assert.equal(JSON.stringify(audit.data).includes('outcome'), false);
  assert.deepEqual(audit.data.errors, []);
});

test('doctor rejects missing logs, unexpected task files and symlinks', async t => {
  const root = await fixture(t);
  await writeConfig(root, fastConfig());
  const created = (await cli(root, createArgs('compile'))).data;
  const taskDir = path.join(root, '.dev_sim_data/tasks/compile', created.id);
  await rm(path.join(taskDir, 'timeline.json'));
  await writeFile(path.join(taskDir, 'unexpected.json'), '{}');
  await writeFile(path.join(root, '.dev_sim/bad.json'), '{');
  const audit = await cli(root, ['doctor']);
  assert.equal(audit.code, 1);
  assert.equal(audit.data.error.code, 'DATA_ERROR');
  assert.equal(audit.data.error.details.report.valid, false);
  assert.ok(audit.data.error.details.report.errors.length >= 2);
  assert.doesNotMatch(audit.stderr, /bad\.json/);
  const other = await fixture(t);
  await symlink(other, path.join(root, '.dev_sim_data/external'));
  const withLink = await cli(root, ['doctor']);
  assert.ok(withLink.data.error.details.report.errors.some(e => e.message.includes('symlink')));
  const emptyRoot = await fixture(t);
  await mkdir(path.join(emptyRoot, '.dev_sim_data/tasks/compile', `compile_${'0'.repeat(32)}`), { recursive: true });
  assert.equal((await cli(emptyRoot, ['doctor'])).code, 1);
});

test('doctor validates JSON evidence and reports active lock/temp files separately', async t => {
  const root = await fixture(t);
  await mkdir(path.join(root, '.dev_sim_data/validations/run'), { recursive: true });
  await writeFile(path.join(root, '.dev_sim_data/validations/run/observations.jsonl'), '{"status":"running"}\n');
  await writeFile(path.join(root, '.dev_sim_data/skill-install.lock'), '{"pid":123}');
  const audit = await cli(root, ['doctor']);
  assert.equal(audit.data.valid, true);
  assert.equal(audit.data.warnings.length, 1);
  await writeFile(path.join(root, '.dev_sim_data/validations/run/observations.jsonl'), 'broken\n');
  assert.equal((await cli(root, ['doctor'])).code, 1);
  assert.equal((await cli(root, ['doctor', '--config', 'x'])).code, 2);
});
