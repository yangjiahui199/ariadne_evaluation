import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile, writeFile, rm } from 'node:fs/promises';
import path from 'node:path';
import { defaultConfig, resolveContext } from '../src/config.js';
import { KINDS } from '../src/capabilities.js';
import { TaskStore } from '../src/store.js';
import { PARAMS, fixture, writeConfig, cli, createArgs } from './helpers.js';

const EPOCH = Date.parse('2026-11-23T00:00:00.000Z');

for (const kind of KINDS) {
  test(`${kind}: disk failure config is consumed once per task and subsequent changes affect only new tasks`, async t => {
    const root = await fixture(t);
    let now = EPOCH;
    const open = async () => new TaskStore(await resolveContext({ cwd: root }), { clock: () => now });
    const config = defaultConfig();
    assert.equal(config.capabilities[kind].failure_probability, 0);
    await writeConfig(root, config);
    const first = await (await open()).create(kind, PARAMS[kind], 'before-change');
    config.capabilities[kind].failure_probability = 1;
    await writeConfig(root, config);
    const second = await (await open()).create(kind, PARAMS[kind], 'after-change');
    const firstFile = path.join(root, '.dev_sim_data/tasks', kind, first.id, 'task.json');
    const secondFile = path.join(root, '.dev_sim_data/tasks', kind, second.id, 'task.json');
    assert.equal(JSON.parse(await readFile(firstFile)).simulation.failure_probability, 0);
    assert.equal(JSON.parse(await readFile(secondFile)).simulation.failure_probability, 1);
    assert.equal((await (await open()).create(kind, PARAMS[kind], 'before-change')).reused, true);
    now = Math.max(Date.parse(first.estimated_finish_at), Date.parse(second.estimated_finish_at));
    assert.equal((await (await open()).get(kind, first.id)).status, 'succeeded');
    assert.equal((await (await open()).get(kind, second.id)).status, 'failed');
    // Removing the file restores zero defaults for future tasks, not old ones.
    await rm(path.join(root, '.dev_sim/config.json'));
    const third = await (await open()).create(kind, PARAMS[kind], 'default-restored');
    now = Date.parse(third.estimated_finish_at);
    assert.equal((await (await open()).get(kind, third.id)).status, 'succeeded');
    assert.equal((await (await open()).get(kind, second.id)).status, 'failed');
  });

  test(`CLI ${kind}: broken current config cannot prevent querying or canceling an existing task`, async t => {
    const root = await fixture(t);
    const created = await cli(root, createArgs(kind));
    assert.equal(created.code, 0);
    await writeConfig(root, {});
    await writeFile(path.join(root, '.dev_sim/config.json'), '{broken');
    for (const action of ['status', 'progress', 'metrics', 'get', 'logs']) {
      const result = await cli(root, [kind, action, created.data.id]);
      assert.equal(result.code, 0, result.stderr);
    }
    assert.equal((await cli(root, [kind, 'list'])).code, 0);
    assert.equal((await cli(root, [kind, 'cancel', created.data.id])).data.status, 'canceled');
    assert.equal((await cli(root, createArgs(kind))).code, 2);
    assert.equal((await cli(root, createArgs(kind))).data.error.code, 'CONFIG_ERROR');
  });
}

test('CLI preserves a task scheduled by an older release with timing overrides', async t => {
  const root = await fixture(t);
  const context = await resolveContext({ cwd: root });
  // Reproduce the already-persisted plan without enabling CLI timing overrides.
  context.config.time_scale = 1000;
  context.config.capabilities.compile.duration_seconds = { min: 120, max: 120 };
  const store = new TaskStore(context, { clock: () => EPOCH });
  const created = await store.create('compile', PARAMS.compile, 'legacy-timing');
  const finish = Date.parse(created.estimated_finish_at);
  assert.equal(finish - EPOCH, 120);
  const before = await cli(root, ['compile', 'get', created.id], { now: finish - 1 });
  assert.equal(before.code, 0, before.stderr);
  assert.equal(before.data.status, 'running');
  const done = await cli(root, ['compile', 'get', created.id], { now: finish });
  assert.equal(done.code, 0, done.stderr);
  assert.equal(done.data.status, 'succeeded');
  assert.equal(done.data.finished_at, created.estimated_finish_at);
  const reused = await cli(root, [...createArgs('compile'), '--request-id', 'legacy-timing'], { now: finish });
  assert.equal(reused.code, 0, reused.stderr);
  assert.equal(reused.data.reused, true);
  assert.equal(reused.data.estimated_finish_at, created.estimated_finish_at);
});

test('legacy failure records without incident metadata remain readable and terminal-only', async t => {
  const root = await fixture(t);
  const context = await resolveContext({ cwd: root });
  context.config.capabilities.compile.failure_probability = 1;
  let now = EPOCH;
  const store = new TaskStore(context, { clock: () => now });
  const created = await store.create('compile', PARAMS.compile, 'legacy-failure');
  const dir = store.directory('compile', created.id);
  const taskFile = path.join(dir, 'task.json');
  const logFile = path.join(dir, 'timeline.json');
  const record = JSON.parse(await readFile(taskFile));
  const scheduled = record.runtime_incident.occurred_at;
  const timeline = JSON.parse(await readFile(logFile));
  const missingIncidentLog = timeline.filter(event => event.level !== 'error' || event.timestamp !== scheduled)
    .map((event, index) => ({ ...event, seq: index + 1 }));
  await writeFile(logFile, JSON.stringify(missingIncidentLog));
  await assert.rejects(store.logs('compile', created.id), { code: 'DATA_ERROR' });

  const badRecord = structuredClone(record);
  badRecord.runtime_incident.occurred_at = record.simulation.finishes_at;
  await writeFile(taskFile, JSON.stringify(badRecord));
  await assert.rejects(store.metrics('compile', created.id), { code: 'DATA_ERROR' });

  delete record.runtime_incident;
  delete record.simulation.samples.incident;
  await writeFile(taskFile, JSON.stringify(record));
  now = Date.parse(record.simulation.finishes_at) - 1;
  const running = await store.metrics('compile', created.id);
  assert.equal(running.status, 'running');
  assert.deepEqual(running.error_metrics, { error_count: 0, failed_stage_count: 0, latest_error: null, incident: null });
  assert.equal((await store.logs('compile', created.id)).entries.some(event => event.level === 'error'), false);
  now++;
  const failed = await store.metrics('compile', created.id);
  assert.equal(failed.status, 'failed');
  assert.deepEqual(failed.error_metrics, { error_count: 1, failed_stage_count: 1, latest_error: record.error, incident: null });
});

test('private overrides preserve defaults for other capabilities', async t => {
  const root = await fixture(t);
  assert.ok(Object.values((await resolveContext({ cwd: root })).config.capabilities).every(x => x.failure_probability === 0));
  await writeConfig(root, { capabilities: { compile: { failure_probability: 0.7 } } });
  const mixed = (await resolveContext({ cwd: root })).config;
  assert.equal(mixed.capabilities.compile.failure_probability, 0.7);
  assert.ok(KINDS.filter(k => k !== 'compile').every(k => mixed.capabilities[k].failure_probability === 0));
});

test('semantically corrupt task plans, cancellation records, and log timelines fail explicitly', async t => {
  const root = await fixture(t);
  const store = new TaskStore(await resolveContext({ cwd: root }), { clock: () => EPOCH });
  const created = await store.create('compile', PARAMS.compile);
  const dir = store.directory('compile', created.id);
  const file = path.join(dir, 'task.json');
  const original = JSON.parse(await readFile(file));
  const mutations = [
    x => { x.simulation.wall_duration_ms = 1; },
    x => { x.simulation.duration_seconds = '1800'; },
    x => { x.simulation.time_scale = 0; },
    x => { x.simulation.starts_at = '2025-01-01T00:00:00.000Z'; },
    x => { x.stages[1].ends_at = x.created_at; },
    x => { x.simulation.failure_probability = 1; },
    x => { x.error = { code: 'not-a-success', message: 'x' }; },
    x => { delete x.request_id; },
  ];
  for (const mutate of mutations) {
    const data = structuredClone(original);
    mutate(data);
    await writeFile(file, JSON.stringify(data));
    await assert.rejects(store.get('compile', created.id), { code: 'DATA_ERROR' });
  }
  await writeFile(file, JSON.stringify(original));
  for (const cancellation of [null, {}, { canceled_at: original.created_at, reason: '' }]) {
    await writeFile(path.join(dir, 'cancellation.json'), JSON.stringify(cancellation));
    await assert.rejects(store.get('compile', created.id), { code: 'DATA_ERROR' });
  }
  await rm(path.join(dir, 'cancellation.json'));
  const logsFile = path.join(dir, 'timeline.json');
  const timeline = JSON.parse(await readFile(logsFile));
  timeline[1].timestamp = '2000-01-01T00:00:00.000Z';
  await writeFile(logsFile, JSON.stringify(timeline));
  await assert.rejects(store.logs('compile', created.id), { code: 'DATA_ERROR' });
});
