import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdir, readFile, readdir, writeFile, access } from 'node:fs/promises';
import path from 'node:path';
import { KINDS, CAPABILITIES } from '../src/capabilities.js';
import { defaultConfig } from '../src/config.js';
import { PARAMS, fixture, writeConfig, fastConfig, cli, createArgs } from './helpers.js';

function ok(result) {
  assert.equal(result.code, 0, result.stderr);
  assert.equal(result.stderr, '');
  return result.data;
}

test('CLI help and commands do not expose or write execution settings', async t => {
  const root = await fixture(t);
  const help = ok(await cli(root, ['--help'], { json: false }));
  for (const kind of KINDS) assert.ok(help.includes(`dev_sim ${kind} create`));
  assert.ok(help.includes('dev_sim <kind> metrics <id>'));
  assert.doesNotMatch(help, /--config|config show|dev_sim init|time_scale/);
  assert.equal(ok(await cli(root, ['--version'])).version, '0.2.9');
  for (const args of [['init', '--seed', 'demo'], ['config', 'show'], ['config', 'validate'], [...createArgs('compile'), '--config', 'profile.json']]) {
    assert.equal((await cli(root, args)).code, 2, JSON.stringify(args));
  }
  await assert.rejects(access(path.join(root, '.dev_sim')), { code: 'ENOENT' });
  await assert.rejects(access(path.join(root, '.dev_sim_data')), { code: 'ENOENT' });
});

test('legacy timing overrides cannot shorten any CLI task and stay out of responses', async t => {
  const root = await fixture(t);
  await writeConfig(root, fastConfig());
  for (const kind of KINDS) {
    const created = ok(await cli(root, createArgs(kind)));
    const [min, max] = CAPABILITIES[kind].duration;
    assert.ok(created.duration_seconds >= min && created.duration_seconds <= max);
    const finish = Date.parse(created.estimated_finish_at);
    assert.equal(finish - Date.parse(created.created_at), created.duration_seconds * 1000);
    const fetched = ok(await cli(root, [kind, 'get', created.id], { now: finish - 1 }));
    assert.equal(fetched.status, 'running');
    const progress = ok(await cli(root, [kind, 'progress', created.id], { now: finish - 1 }));
    assert.equal(progress.remaining_seconds, 0.001);
    const listed = ok(await cli(root, [kind, 'list']));
    const canceled = ok(await cli(root, [kind, 'cancel', created.id]));
    for (const task of [created, fetched, progress, ...listed.tasks, canceled]) {
      assert.doesNotMatch(JSON.stringify(task), /time_scale|failure_probability|config_path/);
    }
  }
});

for (const kind of KINDS) {
  test(`CLI ${kind}: the scheduled incident becomes visible at its timestamp and is stable across queries`, async t => {
    const root = await fixture(t);
    await writeConfig(root, { capabilities: { [kind]: { failure_probability: 1 } } });
    const created = ok(await cli(root, createArgs(kind)));
    const dir = path.join(root, '.dev_sim_data/tasks', kind, created.id);
    const taskFile = path.join(dir, 'task.json');
    const initialRecord = await readFile(taskFile, 'utf8');
    const start = Date.parse(created.created_at);
    const finish = Date.parse(created.estimated_finish_at);
    const faultAt = Date.parse(JSON.parse(initialRecord).runtime_incident.occurred_at);
    assert.ok(start < faultAt && faultAt < finish - 1);
    assert.equal(Object.hasOwn(created, 'runtime_incident'), false);
    const metrics = async now => ok(await cli(root, [kind, 'metrics', '--id', created.id], { now }));
    const noErrors = { error_count: 0, failed_stage_count: 0, latest_error: null, incident: null };
    const queued = await metrics(start);
    assert.equal(queued.status, 'queued');
    assert.equal(queued.current_stage, 'queue');
    assert.equal(queued.normal_metrics.current_stage_elapsed_seconds, null);
    assert.equal(queued.normal_metrics.progress_percent, 0);
    assert.deepEqual(queued.error_metrics, noErrors);

    const running = await metrics(faultAt - 1);
    assert.equal(running.status, 'running');
    assert.deepEqual(running.error_metrics, noErrors);
    const beforeLogs = ok(await cli(root, [kind, 'logs', created.id], { now: faultAt - 1 }));
    assert.ok(beforeLogs.entries.every(entry => entry.level !== 'error'));

    const atFault = await metrics(faultAt);
    assert.equal(atFault.status, 'running');
    const failureStage = CAPABILITIES[kind].stages[CAPABILITIES[kind].failureStage][0];
    const error = { code: CAPABILITIES[kind].failure[0], message: CAPABILITIES[kind].failure[1], stage: failureStage };
    const incident = { ...error, occurred_at: new Date(faultAt).toISOString(), severity: 'critical', requires_stop: true, retryable: kind === 'deploy' };
    assert.deepEqual(atFault.error_metrics, { error_count: 1, failed_stage_count: 0, latest_error: error, incident });
    assert.deepEqual((await metrics(faultAt)).error_metrics, atFault.error_metrics);
    const seenLogs = ok(await cli(root, [kind, 'logs', created.id, '--after', String(beforeLogs.next_after)], { now: faultAt }));
    assert.ok(seenLogs.entries.some(entry => entry.level === 'error' && entry.timestamp === incident.occurred_at && entry.message.includes(error.code)));
    // Even changing the file after creation cannot change this task's observation.
    await writeConfig(root, { capabilities: { [kind]: { failure_probability: 0 } } });
    const last = await metrics(finish - 1);
    assert.equal(last.id, created.id);
    assert.equal(last.kind, kind);
    assert.equal(last.status, 'running');
    assert.equal(Date.parse(last.observed_at), finish - 1);
    assert.equal(last.estimated_finish_at, created.estimated_finish_at);
    assert.equal(last.current_stage, CAPABILITIES[kind].stages[CAPABILITIES[kind].failureStage][0]);
    assert.ok(last.normal_metrics.progress_percent > running.normal_metrics.progress_percent);
    assert.equal(last.normal_metrics.remaining_seconds, 0.001);
    assert.ok(last.normal_metrics.current_stage_elapsed_seconds > 0);
    assert.deepEqual(last.error_metrics, atFault.error_metrics);

    const failed = await metrics(finish);
    assert.equal(failed.status, 'failed');
    assert.equal(failed.normal_metrics.progress_percent, 100);
    assert.equal(failed.normal_metrics.remaining_seconds, 0);
    assert.equal(failed.normal_metrics.current_stage_elapsed_seconds, null);
    assert.equal(failed.normal_metrics.stages_succeeded, CAPABILITIES[kind].failureStage);
    assert.equal(failed.normal_metrics.stages_total, CAPABILITIES[kind].stages.length);
    assert.deepEqual(failed.error_metrics, {
      error_count: 1, failed_stage_count: 1, latest_error: error, incident: { ...incident, requires_stop: false },
    });
    for (const snapshot of [queued, running, atFault, last, failed]) {
      for (const field of ['simulation', 'samples', 'outcome', 'timeline', 'result']) assert.equal(Object.hasOwn(snapshot, field), false);
    }
    assert.equal(await readFile(taskFile, 'utf8'), initialRecord);
    assert.deepEqual((await readdir(dir)).sort(), ['task.json', 'timeline.json']);
  });

  test(`CLI ${kind}: create, persisted completion, separate queries, pagination, list and terminal cancel`, async t => {
    const root = await fixture(t);
    await writeConfig(root, fastConfig(0));
    const created = ok(await cli(root, createArgs(kind)));
    assert.match(created.id, new RegExp(`^${kind}_[0-9a-f]{32}$`));
    assert.equal(created.reused, false);
    // Each command is a fresh OS process; there is no task worker to keep alive.
    const terminal = { now: Date.parse(created.estimated_finish_at) };
    const status = ok(await cli(root, [kind, 'status', created.id], terminal));
    assert.equal(status.status, 'succeeded');
    assert.equal(status.parameters, undefined);
    const progress = ok(await cli(root, [kind, 'progress', '--id', created.id], terminal));
    assert.equal(progress.progress_percent, 100);
    assert.equal(progress.remaining_seconds, 0);
    const metrics = ok(await cli(root, [kind, 'metrics', created.id], terminal));
    assert.equal(metrics.status, 'succeeded');
    assert.equal(metrics.normal_metrics.stages_succeeded, metrics.normal_metrics.stages_total);
    assert.equal(metrics.error_metrics.error_count, 0);
    const detail = ok(await cli(root, [kind, 'details', created.id], terminal));
    assert.deepEqual(detail.parameters, PARAMS[kind]);
    assert.equal(detail.result.simulated, true);
    assert.ok(detail.stages.every(s => s.status === 'succeeded'));
    assert.equal(detail.error, null);
    assert.equal(detail.simulation, undefined);
    const dir = path.join(root, '.dev_sim_data/tasks', kind, created.id);
    assert.equal(JSON.parse(await readFile(path.join(dir, 'task.json'))).id, created.id);
    const allLogs = ok(await cli(root, [kind, 'logs', created.id], terminal));
    const page1 = ok(await cli(root, [kind, 'logs', created.id, '--limit', '2'], terminal));
    assert.equal(page1.entries.length, 2);
    assert.equal(page1.has_more, true);
    const page2 = ok(await cli(root, [kind, 'logs', created.id, '--after', String(page1.next_after)], terminal));
    assert.deepEqual([...page1.entries, ...page2.entries], allLogs.entries);
    assert.equal(page2.has_more, false);
    assert.equal(ok(await cli(root, [kind, 'list', '--status', 'succeeded'], terminal)).total, 1);
    assert.equal(ok(await cli(root, [kind, 'list', '--status', 'failed'], terminal)).total, 0);
    const canceled = ok(await cli(root, [kind, 'cancel', created.id], terminal));
    assert.equal(canceled.changed, false);
    assert.equal(canceled.status, 'succeeded');
    const textLogs = ok(await cli(root, [kind, 'logs', created.id], { ...terminal, json: false }));
    assert.ok(textLogs.includes('Task succeeded'));
    assert.deepEqual((await readdir(root)).sort(), ['.dev_sim', '.dev_sim_data', '.git']);
  });

  test(`CLI ${kind}: failure probability 1 yields persisted failure and detailed error logs`, async t => {
    const root = await fixture(t);
    await writeConfig(root, fastConfig(1));
    const created = ok(await cli(root, createArgs(kind)));
    const terminal = { now: Date.parse(created.estimated_finish_at) };
    const failed = ok(await cli(root, [kind, 'get', created.id], terminal));
    assert.equal(failed.status, 'failed');
    assert.ok(failed.error.code);
    assert.equal(failed.result, null);
    const logs = ok(await cli(root, [kind, 'logs', created.id], terminal));
    assert.ok(logs.entries.some(e => e.level === 'error' && e.message.includes(failed.error.code)));
    const again = ok(await cli(root, [kind, 'cancel', created.id], terminal));
    assert.equal(again.changed, false);
    assert.equal(again.status, 'failed');
    assert.equal(ok(await cli(root, [kind, 'list', '--status', 'failed'], terminal)).total, 1);
  });

  test(`CLI ${kind}: cancellation is durable and parameter validation has no task side effects`, async t => {
    const root = await fixture(t);
    for (const missing of CAPABILITIES[kind].required) {
      const params = { ...PARAMS[kind] };
      delete params[missing];
      const result = await cli(root, createArgs(kind, params));
      assert.equal(result.code, 2);
      assert.equal(result.data.error.code, 'VALIDATION_ERROR');
      assert.equal(result.stdout, '');
    }
    await assert.rejects(access(path.join(root, '.dev_sim_data')), { code: 'ENOENT' });
    const created = ok(await cli(root, createArgs(kind)));
    assert.equal(created.status, 'queued');
    const before = ok(await cli(root, [kind, 'logs', created.id]));
    assert.equal(before.entries.some(e => e.level === 'error'), false);
    const canceled = ok(await cli(root, [kind, 'cancel', created.id, '--reason', 'New revision supersedes this task']));
    assert.equal(canceled.changed, true);
    assert.equal(canceled.status, 'canceled');
    const persisted = ok(await cli(root, [kind, 'get', created.id]));
    assert.equal(persisted.progress_percent, canceled.progress_percent);
    assert.equal(persisted.finished_at, canceled.finished_at);
    assert.equal(persisted.cancellation.reason, 'New revision supersedes this task');
    const metrics = ok(await cli(root, [kind, 'metrics', created.id], { now: Date.parse(created.estimated_finish_at) }));
    assert.equal(metrics.status, 'canceled');
    assert.equal(metrics.normal_metrics.progress_percent, canceled.progress_percent);
    assert.equal(metrics.error_metrics.error_count, 0);
    assert.equal(ok(await cli(root, [kind, 'cancel', created.id])).changed, false);
    const logs = ok(await cli(root, [kind, 'logs', created.id]));
    assert.equal(logs.entries.filter(e => e.level === 'warn').length, 1);
    assert.equal(ok(await cli(root, [kind, 'list', '--status', 'canceled'])).total, 1);
  });
}

test('CLI cancellation freezes incident visibility and a retry needs an explicit new request', async t => {
  const root = await fixture(t);
  const kind = 'deploy';
  const settings = probability => ({ seed: 'retry-demo', capabilities: { deploy: { failure_probability: probability } } });
  await writeConfig(root, settings(1));
  const submit = async (request, now) => ok(await cli(root, [...createArgs(kind), '--request-id', request], { now }));
  const readPlan = async id => JSON.parse(await readFile(path.join(root, '.dev_sim_data/tasks', kind, id, 'task.json'), 'utf8'));
  const canceledEarly = await submit('stop-early');
  const earlyFault = Date.parse((await readPlan(canceledEarly.id)).runtime_incident.occurred_at);
  assert.equal(ok(await cli(root, [kind, 'cancel', canceledEarly.id], { now: earlyFault - 1 })).status, 'canceled');
  assert.equal(ok(await cli(root, [kind, 'metrics', canceledEarly.id], { now: earlyFault + 1 })).error_metrics.incident, null);
  assert.ok(ok(await cli(root, [kind, 'logs', canceledEarly.id], { now: earlyFault + 1 })).entries.every(entry => entry.level !== 'error'));

  const original = await submit('first-try');
  const faultAt = Date.parse((await readPlan(original.id)).runtime_incident.occurred_at);
  const atFault = { now: faultAt };
  const observed = ok(await cli(root, [kind, 'metrics', original.id], atFault));
  assert.equal(observed.status, 'running');
  assert.equal(observed.error_metrics.incident.requires_stop, true);
  assert.equal(observed.error_metrics.incident.retryable, true);
  assert.equal(ok(await cli(root, [kind, 'list'], atFault)).total, 2);
  const canceled = ok(await cli(root, [kind, 'cancel', original.id, '--reason', observed.error_metrics.incident.code], atFault));
  assert.equal(canceled.status, 'canceled');
  const afterCancel = ok(await cli(root, [kind, 'metrics', original.id], { now: faultAt + 1 }));
  assert.equal(afterCancel.status, 'canceled');
  assert.deepEqual(afterCancel.error_metrics.incident, { ...observed.error_metrics.incident, requires_stop: false });

  await writeConfig(root, settings(0));
  const same = await submit('first-try', faultAt + 1);
  assert.equal(same.status, 'canceled');
  assert.equal(same.id, original.id);
  assert.equal(same.reused, true);
  const fresh = await submit('second-try', faultAt + 1);
  assert.notEqual(fresh.id, original.id);
  assert.equal(fresh.reused, false);
  const done = ok(await cli(root, [kind, 'metrics', fresh.id], { now: Date.parse(fresh.estimated_finish_at) }));
  assert.equal(done.status, 'succeeded');
  assert.equal(done.error_metrics.incident, null);
});

test('CLI concurrent processes deduplicate create and cancel requests', async t => {
  const root = await fixture(t);
  const results = await Promise.all(Array.from({ length: 8 }, () => cli(root, [...createArgs('compile'), '--request-id', 'parallel-submit'])));
  const tasks = results.map(ok);
  assert.equal(new Set(tasks.map(x => x.id)).size, 1);
  assert.equal(tasks.filter(x => !x.reused).length, 1);
  const id = tasks[0].id;
  const conflict = await cli(root, [...createArgs('compile', { ...PARAMS.compile, ref: 'different' }), '--request-id', 'parallel-submit']);
  assert.equal(conflict.code, 4);
  assert.equal(conflict.data.error.code, 'CONFLICT');
  const cancels = (await Promise.all(Array.from({ length: 8 }, (_, i) => cli(root, ['compile', 'cancel', id, '--reason', `client-${i}`])))).map(ok);
  assert.equal(cancels.filter(x => x.changed).length, 1);
  assert.equal(new Set(cancels.map(x => x.cancellation.reason)).size, 1);
  assert.equal(ok(await cli(root, ['compile', 'list'])).total, 1);
  assert.equal(ok(await cli(root, [...createArgs('compile'), '--request-id', 'parallel-submit'])).status, 'canceled');
});

test('CLI uses only the project root file for new tasks and pins old tasks', async t => {
  const root = await fixture(t);
  const sub = path.join(root, 'packages/worker');
  await writeConfig(sub, fastConfig(0));
  await writeConfig(root, fastConfig(1));
  const created = ok(await cli(sub, [...createArgs('compile'), '--request-id', 'nested']));
  const terminal = { now: Date.parse(created.estimated_finish_at) };
  assert.equal(ok(await cli(root, ['compile', 'get', created.id], terminal)).status, 'failed');
  await assert.rejects(access(path.join(sub, '.dev_sim_data')), { code: 'ENOENT' });
  await writeConfig(root, fastConfig(0));
  assert.equal(ok(await cli(sub, ['compile', 'get', created.id], terminal)).status, 'failed');
  assert.equal(ok(await cli(sub, [...createArgs('compile'), '--request-id', 'nested'])).reused, true);
  const elsewhere = await fixture(t, { git: false });
  const next = ok(await cli(elsewhere, [...createArgs('compile'), '--project-root', root]));
  assert.equal(ok(await cli(root, ['compile', 'get', next.id], { now: Date.parse(next.estimated_finish_at) })).status, 'succeeded');
});

test('CLI seeded scenarios replay in another project with the same request key', async t => {
  const root1 = await fixture(t);
  const root2 = await fixture(t);
  const config = defaultConfig();
  config.seed = 'repeatable-scenario';
  config.capabilities.ab.failure_probability = 0.5;
  await writeConfig(root1, config);
  await writeConfig(root2, config);
  const a = ok(await cli(root1, [...createArgs('ab'), '--request-id', 'experiment-4']));
  const b = ok(await cli(root2, [...createArgs('ab'), '--request-id', 'experiment-4']));
  assert.equal(a.id, b.id);
  assert.equal(a.duration_seconds, b.duration_seconds);
  const record = async (root, id) => JSON.parse(await readFile(path.join(root, '.dev_sim_data/tasks/ab', id, 'task.json')));
  assert.deepEqual((await record(root1, a.id)).simulation.samples, (await record(root2, b.id)).simulation.samples);
});

test('CLI rejects malformed args/config/IDs with structured errors and does not execute input text', async t => {
  const root = await fixture(t);
  const invalidCommands = [
    ['compile', 'create', '--repo', 'r', '--ref'],
    ['compile', 'create', '--repo', 'r', '--ref', 'x', '--repo', 'other'],
    [...createArgs('compile'), '--unknown', 'x'],
    ['compile', 'status', '../../etc/passwd'],
    ['compile', 'logs', `compile_${'0'.repeat(32)}`, '--limit', '0'],
    ['compile', 'list', '--limit', 'NaN'],
    ['compile', 'list', '--status', 'done'],
    [...createArgs('compile'), '--request-id', '../escape'],
    [...createArgs('ab', { ...PARAMS.ab, traffic_percent: 101 })],
    [...createArgs('cd', { ...PARAMS.cd, strategy: 'unsafe' })],
    ['compile', 'progress', '--id', 'x', 'y'],
    ['unknown', 'create'],
    ['compile', 'unknown'],
  ];
  for (const args of invalidCommands) {
    const response = await cli(root, args);
    assert.equal(response.code, 2, JSON.stringify(args));
    assert.equal(response.stdout, '');
    assert.equal(response.data.error.code, 'VALIDATION_ERROR');
  }
  const missing = await cli(root, ['compile', 'get', `compile_${'0'.repeat(32)}`]);
  assert.equal(missing.code, 3);
  const marker = path.join(root, 'must-not-exist');
  const opaque = `$(touch ${marker})`;
  const task = ok(await cli(root, createArgs('compile', { repo: opaque, ref: '`echo test`' })));
  assert.equal(task.parameters.repo, opaque);
  await assert.rejects(access(marker), { code: 'ENOENT' });
  await writeConfig(root, { capabilities: { compile: { failure_probability: 2 } } });
  assert.equal((await cli(root, createArgs('compile'))).data.error.code, 'CONFIG_ERROR');
  await writeFile(path.join(root, '.dev_sim/config.json'), '{');
  const broken = await cli(root, createArgs('compile'));
  assert.doesNotMatch(broken.stderr, /config\.json|failure_probability|time_scale/);
  assert.equal(broken.code, 2);
  assert.equal(broken.data.error.code, 'CONFIG_ERROR');
});

test('CLI capabilities are independent and caller-supplied references do not require prior tasks', async t => {
  const root = await fixture(t);
  await writeConfig(root, fastConfig());
  const release = ok(await cli(root, createArgs('cd')));
  assert.equal(ok(await cli(root, ['cd', 'status', release.id], { now: Date.parse(release.estimated_finish_at) })).status, 'succeeded');
  assert.equal(ok(await cli(root, ['compile', 'list'])).total, 0);
  assert.equal(ok(await cli(root, ['deploy', 'list'])).total, 0);
  assert.equal(ok(await cli(root, ['test', 'list'])).total, 0);
  assert.equal(ok(await cli(root, ['ab', 'list'])).total, 0);
});
