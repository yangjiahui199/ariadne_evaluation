import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdir, readFile, writeFile, readdir, access } from 'node:fs/promises';
import path from 'node:path';
import { KINDS, validateParams } from '../src/capabilities.js';
import { defaultConfig, validateConfig, resolveContext } from '../src/config.js';
import { makeTask, projectTask, projectLogs, samples } from '../src/engine.js';
import { TaskStore } from '../src/store.js';
import { PARAMS, fixture, writeConfig } from './helpers.js';

const EPOCH = Date.parse('2026-11-23T00:00:00.000Z');
const bad = fn => assert.throws(fn, { code: 'VALIDATION_ERROR' });

test('all default duration ranges and failure settings match the requested contract', () => {
  const config = defaultConfig();
  assert.equal(config.time_scale, 1);
  assert.deepEqual(Object.values(config.capabilities).map(x => x.duration_seconds), [
    { min: 1800, max: 3000 }, { min: 1200, max: 2400 }, { min: 1800, max: 3000 },
    { min: 7200, max: 14400 }, { min: 36000, max: 54000 },
  ]);
  assert.ok(Object.values(config.capabilities).every(x => x.failure_probability === 0));
  config.capabilities.compile.failure_probability = 1;
  assert.equal(defaultConfig().capabilities.compile.failure_probability, 0);
});

test('configuration ignores legacy timing fields and validates active settings', () => {
  for (const [scale, duration] of [[60, { min: 1, max: 1 }], ['invalid', { min: 0 }]]) {
    const result = validateConfig({ seed: 42, time_scale: scale, capabilities: { compile: { duration_seconds: duration, failure_probability: 0.5 } } });
    assert.equal(result.seed, 42);
    assert.equal(result.time_scale, 1);
    assert.deepEqual(result.capabilities.compile.duration_seconds, { min: 1800, max: 3000 });
    assert.equal(result.capabilities.compile.failure_probability, 0.5);
    assert.equal(result.capabilities.cd.failure_probability, 0);
  }
  for (const input of [null, [], { version: 2 }, { extra: 1 },
    { seed: {} }, { capabilities: [] }, { capabilities: { build: {} } }, { capabilities: { compile: { typo: 1 } } },
    ...[-0.1, 1.1, '0.1', null, NaN].map(p => ({ capabilities: { compile: { failure_probability: p } } })),
  ]) bad(() => validateConfig(input));
});

test('each capability validates required parameters and only its own options', () => {
  for (const kind of KINDS) {
    assert.deepEqual(validateParams(kind, PARAMS[kind]), PARAMS[kind]);
    bad(() => validateParams(kind, {}));
    bad(() => validateParams(kind, { ...PARAMS[kind], unexpected: 'x' }));
    bad(() => validateParams(kind, { ...PARAMS[kind], [Object.keys(PARAMS[kind])[0]]: '  ' }));
  }
  bad(() => validateParams('__proto__', {}));
  bad(() => validateParams('compile', { repo: 'x\n', ref: 'a' }));
  bad(() => validateParams('ab', { ...PARAMS.ab, candidate: PARAMS.ab.baseline }));
  for (const traffic_percent of [0, 101, '10', NaN]) bad(() => validateParams('ab', { ...PARAMS.ab, traffic_percent }));
  bad(() => validateParams('cd', { ...PARAMS.cd, strategy: 'unknown' }));
  assert.deepEqual(validateParams('compile', { repo: ' r ', ref: ' main ' }), { repo: 'r', ref: 'main', target: 'default' });
  assert.deepEqual(validateParams('test', { suite: 'all', env: 'test' }), { suite: 'all', env: 'test' });
});

for (const kind of KINDS) {
  test(`${kind}: selected duration stays in range and all state boundaries are correct`, () => {
    const config = defaultConfig();
    config.capabilities[kind].failure_probability = 0;
    config.seed = 'unit';
    for (let i = 0; i < 50; i++) {
      const { task, timeline } = makeTask({ kind, parameters: PARAMS[kind], config, requestId: `request-${i}`, now: EPOCH });
      const range = config.capabilities[kind].duration_seconds;
      assert.ok(task.simulation.duration_seconds >= range.min && task.simulation.duration_seconds <= range.max);
      assert.equal(task.simulation.wall_duration_ms, task.simulation.duration_seconds * 1000);
      const start = Date.parse(task.simulation.starts_at);
      const end = Date.parse(task.simulation.finishes_at);
      assert.equal(projectTask(task, null, EPOCH).status, 'queued');
      assert.equal(projectTask(task, null, start - 1).status, 'queued');
      const running = projectTask(task, null, start);
      assert.equal(running.status, 'running');
      assert.equal(running.current_stage, task.stages[0].name);
      assert.equal(running.result, null);
      const before = projectTask(task, null, end - 1);
      assert.equal(before.status, 'running');
      assert.ok(before.progress_percent < 100);
      const done = projectTask(task, null, end);
      assert.equal(done.status, 'succeeded');
      assert.equal(done.progress_percent, 100);
      assert.equal(done.remaining_seconds, 0);
      assert.ok(done.stages.every(stage => stage.status === 'succeeded'));
      assert.equal(done.result.simulated, true);
      assert.deepEqual(projectTask(task, null, end + 1e7), done);
      assert.ok(projectLogs(task, timeline, null, start).entries.every(event => Date.parse(event.timestamp) <= start));
      assert.equal(projectLogs(task, timeline, null, end).entries.at(-1).message, 'Task succeeded; simulated result is available.');
    }
  });

  test(`${kind}: forced failure produces a coherent failed stage and diagnostics`, () => {
    const config = defaultConfig();
    config.capabilities[kind].failure_probability = 1;
    const { task, timeline } = makeTask({ kind, parameters: PARAMS[kind], config, now: EPOCH });
    const end = Date.parse(task.simulation.finishes_at);
    const before = projectTask(task, null, end - 1);
    assert.equal(before.error, null);
    assert.equal(before.result, null);
    assert.equal(JSON.stringify(before).includes('failure_probability'), false);
    const incidentAt = Date.parse(task.runtime_incident.occurred_at);
    const failingStage = task.stages.find(stage => stage.outcome === 'failed');
    assert.ok(incidentAt >= Date.parse(failingStage.starts_at) && incidentAt < end);
    assert.equal(projectLogs(task, timeline, null, incidentAt - 1).entries.some(e => e.level === 'error'), false);
    assert.ok(projectLogs(task, timeline, null, incidentAt).entries.some(e => e.level === 'error'));
    const failed = projectTask(task, null, end);
    assert.equal(failed.status, 'failed');
    assert.equal(failed.result, null);
    assert.ok(failed.error.code);
    assert.equal(failed.stages.filter(s => s.status === 'failed').length, 1);
    assert.ok(failed.stages.every(s => ['succeeded', 'failed', 'skipped'].includes(s.status)));
    assert.ok(projectLogs(task, timeline, null, end).entries.some(e => e.message.includes(failed.error.code)));
  });
}

test('seeding supports repeatable independent samples and nontrivial failure probabilities', () => {
  assert.deepEqual(samples(42, 'compile', 'a'), samples(42, 'compile', 'a'));
  assert.notDeepEqual(samples(42, 'compile', 'a'), samples(42, 'compile', 'b'));
  assert.notDeepEqual(samples(42, 'compile', 'a'), samples(42, 'deploy', 'a'));
  const config = defaultConfig();
  config.seed = 'probability';
  config.capabilities.compile.failure_probability = 0.25;
  let failed = 0;
  for (let i = 0; i < 400; i++) {
    const { task } = makeTask({ kind: 'compile', parameters: PARAMS.compile, config, now: EPOCH, requestId: `p-${i}` });
    if (task.simulation.outcome === 'failed') failed++;
  }
  assert.ok(failed > 60 && failed < 140, `expected roughly 25% failures; observed ${failed}/400`);
  const a = makeTask({ kind: 'compile', parameters: PARAMS.compile, config, now: EPOCH, requestId: 'stable' });
  config.capabilities.compile.duration_seconds = { min: 1, max: 1 };
  const b = makeTask({ kind: 'compile', parameters: PARAMS.compile, config, now: EPOCH, requestId: 'stable' });
  assert.equal(a.task.simulation.samples.outcome, b.task.simulation.samples.outcome);
});

test('time scaling preserves simulated duration and CD uses the requested release strategy', () => {
  const config = defaultConfig();
  config.time_scale = 60;
  config.capabilities.cd.failure_probability = 0;
  for (const strategy of ['rolling', 'blue-green', 'canary']) {
    const { task } = makeTask({ kind: 'cd', parameters: { ...PARAMS.cd, strategy }, config, now: EPOCH });
    assert.equal(task.simulation.wall_duration_ms, Math.ceil(task.simulation.duration_seconds * 1000 / 60));
    assert.equal(task.stages[1].name, { rolling: 'rolling_update', 'blue-green': 'prepare_green', canary: 'canary' }[strategy]);
  }
});

test('canceling queued or running tasks freezes progress and suppresses future logs', () => {
  const { task, timeline } = makeTask({ kind: 'compile', parameters: PARAMS.compile, config: defaultConfig(), now: EPOCH });
  for (const fraction of [0.01, 0.5]) {
    const at = EPOCH + Math.floor(task.simulation.wall_duration_ms * fraction);
    const cancellation = { canceled_at: new Date(at).toISOString(), reason: 'test stop' };
    const canceled = projectTask(task, cancellation, at);
    const muchLater = projectTask(task, cancellation, at + 1e9);
    assert.deepEqual(canceled, muchLater);
    assert.equal(canceled.status, 'canceled');
    assert.equal(canceled.remaining_seconds, 0);
    assert.equal(canceled.result, null);
    assert.equal(canceled.error, null);
    const logs = projectLogs(task, timeline, cancellation, at + 1e9);
    assert.ok(logs.entries.every(e => Date.parse(e.timestamp) <= at));
    assert.equal(logs.entries.at(-1).message, 'Task canceled: test stop');
    assert.equal(logs.entries.filter(e => e.message.startsWith('Task canceled')).length, 1);
  }
});

test('logs paginate with stable cursors as time advances', () => {
  const { task, timeline } = makeTask({ kind: 'test', parameters: PARAMS.test, config: defaultConfig(), now: EPOCH });
  const first = projectLogs(task, timeline, null, EPOCH, { after: 0, limit: 1 });
  assert.equal(first.entries.length, 1);
  assert.equal(first.has_more, true);
  const afterEnd = Date.parse(task.simulation.finishes_at) + 1;
  const remaining = projectLogs(task, timeline, null, afterEnd, { after: first.next_after, limit: 100 });
  assert.equal(remaining.has_more, false);
  assert.deepEqual([...first.entries, ...remaining.entries], timeline);
  const empty = projectLogs(task, timeline, null, afterEnd, { after: remaining.next_after, limit: 100 });
  assert.deepEqual(empty.entries, []);
  assert.equal(empty.next_after, remaining.next_after);
});

test('configuration is read only at the Git project root', async t => {
  const root = await fixture(t);
  const sub = path.join(root, 'packages/api/src');
  await mkdir(sub, { recursive: true });
  await writeConfig(root, { seed: 'root' });
  let ctx = await resolveContext({ cwd: sub });
  assert.equal(ctx.project_root, root);
  await writeConfig(path.join(root, 'packages/api'), { seed: 'nested' });
  ctx = await resolveContext({ cwd: sub });
  assert.equal(ctx.config.seed, 'root');
  assert.equal(ctx.config.capabilities.compile.failure_probability, 0);
  assert.equal(ctx.data_dir, path.join(root, '.dev_sim_data'));

});

test('root discovery works with no Git, worktree .git files, and explicit roots', async t => {
  const root = await fixture(t, { git: false });
  const sub = path.join(root, 'child');
  await mkdir(sub);
  assert.equal((await resolveContext({ cwd: sub })).project_root, sub);
  await writeConfig(root, { seed: 'parent' });
  const withoutGit = await resolveContext({ cwd: sub });
  assert.equal(withoutGit.project_root, sub);
  assert.equal(withoutGit.config.seed, null);
  await writeFile(path.join(root, '.git'), 'gitdir: /unused/path');
  const withWorktree = await resolveContext({ cwd: sub });
  assert.equal(withWorktree.project_root, root);
  assert.equal(withWorktree.config.seed, 'parent');
  const other = await fixture(t, { git: false });
  assert.equal((await resolveContext({ cwd: sub, projectRoot: other })).project_root, other);
  await writeFile(path.join(root, '.dev_sim/config.json'), '{broken');
  await assert.rejects(resolveContext({ cwd: sub }), { code: 'CONFIG_ERROR' });
});

test('task snapshots survive config changes and a new store process, and terminal cancel is a no-op', async t => {
  const root = await fixture(t);
  let now = EPOCH;
  const ctx = await resolveContext({ cwd: root });
  ctx.config.capabilities.compile.failure_probability = 0;
  const store = new TaskStore(ctx, { clock: () => now });
  const created = await store.create('compile', PARAMS.compile, 'snapshot');
  const taskDir = store.directory('compile', created.id);
  const before = await readFile(path.join(taskDir, 'task.json'), 'utf8');
  ctx.config.time_scale = 1000;
  ctx.config.capabilities.compile.failure_probability = 1;
  const reopened = new TaskStore(ctx, { clock: () => now });
  assert.deepEqual(await reopened.get('compile', created.id), Object.fromEntries(Object.entries(created).filter(([k]) => k !== 'reused')));
  now = Date.parse(created.estimated_finish_at);
  assert.equal((await reopened.get('compile', created.id)).status, 'succeeded');
  const canceled = await reopened.cancel('compile', created.id);
  assert.equal(canceled.changed, false);
  assert.equal(canceled.status, 'succeeded');
  assert.equal(await readFile(path.join(taskDir, 'task.json'), 'utf8'), before);
  await assert.rejects(access(path.join(taskDir, 'cancellation.json')), { code: 'ENOENT' });
});

test('atomic creation deduplicates concurrent retries, detects conflicts, and lists persisted state', async t => {
  const root = await fixture(t);
  const ctx = await resolveContext({ cwd: root });
  const store = new TaskStore(ctx, { clock: () => EPOCH });
  const created = await Promise.all(Array.from({ length: 12 }, () => store.create('compile', PARAMS.compile, 'same')));
  assert.equal(new Set(created.map(x => x.id)).size, 1);
  assert.equal(created.filter(x => !x.reused).length, 1);
  await assert.rejects(store.create('compile', { ...PARAMS.compile, ref: 'other' }, 'same'), { code: 'CONFLICT' });
  await store.create('compile', PARAMS.compile, 'second');
  const page = await store.list('compile', { limit: 1 });
  assert.equal(page.total, 2);
  assert.equal(page.tasks.length, 1);
  assert.equal(page.has_more, true);
  assert.equal((await store.list('compile', { offset: 1, limit: 1 })).has_more, false);
  assert.equal((await store.list('compile', { status: 'failed' })).total, 0);
  const dirEntries = await readdir(path.join(ctx.data_dir, 'tasks/compile'));
  assert.equal(dirEntries.length, 2);
  assert.ok(dirEntries.every(e => !e.startsWith('.')));
  await assert.rejects(store.get('compile', '../bad'), { code: 'VALIDATION_ERROR' });
  await assert.rejects(store.get('compile', `compile_${'0'.repeat(32)}`), { code: 'NOT_FOUND' });
});

test('concurrent cancellation publishes exactly one record and remains canceled after completion time', async t => {
  const root = await fixture(t);
  let now = EPOCH;
  const store = new TaskStore(await resolveContext({ cwd: root }), { clock: () => now });
  const created = await store.create('deploy', PARAMS.deploy);
  now += 100_000;
  const cancels = await Promise.all(Array.from({ length: 12 }, (_, i) => store.cancel('deploy', created.id, `caller-${i}`)));
  assert.equal(cancels.filter(x => x.changed).length, 1);
  assert.ok(cancels.every(x => x.status === 'canceled'));
  const frozen = await store.get('deploy', created.id);
  now += 1e9;
  assert.deepEqual(await store.get('deploy', created.id), frozen);
  assert.equal((await store.cancel('deploy', created.id)).changed, false);
  assert.equal((await store.logs('deploy', created.id)).entries.filter(e => e.message.startsWith('Task canceled')).length, 1);
  assert.equal((await store.list('deploy', { status: 'canceled' })).total, 1);
  assert.deepEqual((await readdir(store.directory('deploy', created.id))).sort(), ['cancellation.json', 'task.json', 'timeline.json']);
});

test('corrupt task data is reported instead of silently recreating or hiding tasks', async t => {
  const root = await fixture(t);
  const store = new TaskStore(await resolveContext({ cwd: root }), { clock: () => EPOCH });
  const created = await store.create('test', PARAMS.test, 'corrupt');
  const dir = store.directory('test', created.id);
  await writeFile(path.join(dir, 'timeline.json'), '[{}]');
  await assert.rejects(store.logs('test', created.id), { code: 'DATA_ERROR' });
  await writeFile(path.join(dir, 'task.json'), '{broken');
  await assert.rejects(store.get('test', created.id), { code: 'DATA_ERROR' });
  await assert.rejects(store.list('test'), { code: 'DATA_ERROR' });
  await assert.rejects(store.create('test', PARAMS.test, 'corrupt'), { code: 'DATA_ERROR' });
});
