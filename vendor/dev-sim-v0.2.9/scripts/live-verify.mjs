import { execFile } from 'node:child_process';
import { promisify } from 'node:util';
import { mkdir, mkdtemp, rm, writeFile, appendFile, realpath } from 'node:fs/promises';
import { setTimeout as delay } from 'node:timers/promises';
import path from 'node:path';
import os from 'node:os';
import { randomUUID } from 'node:crypto';
import assert from 'node:assert/strict';

// This acceptance runner intentionally uses separate CLI processes and real
// wall-clock delays. It does not import the engine, inject a clock, or edit tasks.
const root = await realpath(process.argv[2] ?? process.cwd());
const command = process.argv[3] ?? 'dev_sim';
const executable = command.includes(path.sep) ? path.resolve(root, command) : command;
const invoke = promisify(execFile);
const runId = `live-${new Date().toISOString().replaceAll(/[:.]/g, '-')}-${randomUUID().slice(0, 8)}`;
const evidence = path.join(root, '.dev_sim_data/validations', runId);
await mkdir(evidence, { recursive: true });
const scenarios = await mkdtemp(path.join(os.tmpdir(), 'dev-sim-live-'));
const began = Date.now();
let sequence = 0;
let appendQueue = Promise.resolve();
async function call(args, expectedCode = 0, cwd = root) {
  const started = new Date().toISOString();
  let stdout, stderr, code;
  try {
    ({ stdout, stderr } = await invoke(executable, [...args, '--project-root', cwd, '--json'], { cwd, timeout: 15000, maxBuffer: 4 * 1024 * 1024 }));
    code = 0;
  } catch (error) {
    if (!Number.isInteger(error.code)) throw error;
    ({ stdout, stderr } = error);
    code = error.code;
  }
  const completed = new Date().toISOString();
  const result = JSON.parse(code === 0 ? stdout : stderr);
  const record = { seq: ++sequence, started_at: started, completed_at: completed, project_root: cwd, args, exit_code: code, result };
  appendQueue = appendQueue.then(() => appendFile(path.join(evidence, 'commands.jsonl'), `${JSON.stringify(record)}\n`));
  await appendQueue;
  assert.equal(code, expectedCode, JSON.stringify(record));
  return result;
}

const kinds = ['compile', 'deploy', 'test', 'ab', 'cd'];
const parameters = {
  compile: ['--repo', 'acceptance/service', '--ref', 'main', '--target', 'server'],
  deploy: ['--service', 'acceptance.api', '--artifact', 'artifact-v2', '--env', 'staging'],
  test: ['--suite', 'regression', '--env', 'staging'],
  ab: ['--baseline', 'artifact-v1', '--candidate', 'artifact-v2', '--metric', 'p99_latency', '--env', 'experiment'],
  cd: ['--service', 'acceptance.api', '--artifact', 'artifact-v2', '--env', 'production', '--strategy', 'canary'],
};
const cases = [];
const pollIntervalMs = 60_000;
const completionGraceMs = 5 * pollIntervalMs;
let deadline = began + completionGraceMs;
async function createCase(kind, mode, projectRoot, settings) {
  const profile = path.join(projectRoot, '.dev_sim', 'config.json');
  await mkdir(path.dirname(profile), { recursive: true });
  await writeFile(profile, `${JSON.stringify(settings, null, 2)}\n`);
  const requestId = `${runId}-${kind}-${mode}`;
  const args = [kind, 'create', ...parameters[kind], '--request-id', requestId];
  const created = await call(args, 0, projectRoot);
  assert.equal(created.status, 'queued');
  const finishAt = Date.parse(created.estimated_finish_at);
  assert.equal(finishAt - Date.parse(created.created_at), created.duration_seconds * 1000);
  deadline = Math.max(deadline, finishAt + completionGraceMs);
  const item = { kind, mode, id: created.id, request_id: requestId, projectRoot, profile, args, created,
    observations: [{ at: new Date().toISOString(), status: created.status, progress_percent: created.progress_percent }], cursor: 0, logs: [], done: false };
  cases.push(item);
  const reused = await call(args, 0, projectRoot);
  assert.equal(reused.id, created.id);
  assert.equal(reused.reused, true);
  assert.equal(reused.estimated_finish_at, created.estimated_finish_at);
  return item;
}

try {
  await call(['skill', 'status', '--agent', 'all']);
  await call(['compile', 'create', '--repo', 'missing-ref'], 2);
  for (const kind of kinds) {
    for (const mode of ['success', 'failure', 'cancel']) {
      const settings = { version: 1, seed: runId, capabilities: { [kind]: { failure_probability: mode === 'failure' ? 1 : 0 } } };
      const item = await createCase(kind, mode, path.join(scenarios, `${kind}-${mode}`), settings);
      if (mode === 'failure') {
        // Edit the same file while its original task is active. This must not
        // change the original outcome or deadline, and will apply to recovery.
        settings.capabilities[kind].failure_probability = 0;
        await writeFile(item.profile, `${JSON.stringify(settings, null, 2)}\n`);
        item.recoverySettings = settings;
      }
    }
  }
  const firstCompile = cases.find(c => c.kind === 'compile' && c.mode === 'success');
  await call(['compile', 'create', '--repo', 'different', '--ref', 'main', '--request-id', firstCompile.request_id], 4, firstCompile.projectRoot);
  console.log(JSON.stringify({ run_id: runId, evidence, tasks_started: cases.length, wall_elapsed_seconds: (Date.now() - began) / 1000 }));
  while (cases.some(c => !c.done)) {
    if (Date.now() > deadline) throw new Error('Live verification exceeded the latest task deadline plus grace period');
    const pending = cases.filter(c => !c.done);
    const recoveries = [];
    for (const item of pending) {
      const progress = await call([item.kind, 'progress', item.id], 0, item.projectRoot);
      item.observations.push({ at: new Date().toISOString(), ...progress });
      const prior = item.observations.at(-2);
      assert.ok(progress.progress_percent >= prior.progress_percent);
      assert.equal(progress.estimated_finish_at, item.created.estimated_finish_at);
      let page;
      do {
        page = await call([item.kind, 'logs', item.id, '--after', String(item.cursor), '--limit', '2'], 0, item.projectRoot);
        for (const entry of page.entries) {
          assert.equal(entry.seq, item.logs.length + 1);
          assert.ok(Date.parse(entry.timestamp) <= Date.now());
          item.logs.push(entry);
        }
        item.cursor = page.next_after;
      } while (page.has_more);
      if (item.mode === 'cancel' && progress.status === 'running' && progress.elapsed_seconds >= 30 && !item.cancellation) {
        item.cancellation = await call([item.kind, 'cancel', item.id, '--reason', 'Live acceptance cancellation after observing running work'], 0, item.projectRoot);
        assert.equal(item.cancellation.changed, true);
        assert.equal(item.cancellation.status, 'canceled');
        item.canceledObservedAt = Date.now();
        continue;
      }
      if (['succeeded', 'failed', 'canceled'].includes(progress.status)) {
        if (item.mode === 'cancel' && Date.now() - item.canceledObservedAt < 10000) continue;
        const final = await call([item.kind, 'get', item.id], 0, item.projectRoot);
        const expected = item.mode === 'failure' ? 'failed' : item.mode === 'cancel' ? 'canceled' : 'succeeded';
        assert.equal(final.status, expected);
        if (expected === 'canceled') {
          assert.equal(final.progress_percent, item.cancellation.progress_percent);
          assert.equal((await call([item.kind, 'cancel', item.id], 0, item.projectRoot)).changed, false);
        } else {
          const finishAt = Date.parse(item.created.estimated_finish_at);
          assert.ok(Date.now() >= finishAt);
          assert.equal(final.elapsed_seconds, (finishAt - Date.parse(item.created.created_at)) / 1000);
          assert.ok(item.observations.some(o => o.status === 'running'));
        }
        assert.ok(item.logs.length > 2);
        assert.equal((await call(item.args, 0, item.projectRoot)).id, item.id);
        item.final = final;
        item.done = true;
        if (item.mode === 'failure') recoveries.push(item);
      }
    }
    for (const failed of recoveries) {
      await createCase(failed.kind, 'recovery', failed.projectRoot, failed.recoverySettings);
      assert.equal((await call([failed.kind, 'status', failed.id], 0, failed.projectRoot)).status, 'failed');
    }
    console.log(JSON.stringify({ run_id: runId, wall_elapsed_seconds: Math.round((Date.now() - began) / 1000), completed: cases.filter(c => c.done).length, total: cases.length,
      active: cases.filter(c => !c.done).map(c => ({ kind: c.kind, mode: c.mode, status: c.observations.at(-1).status, progress: c.observations.at(-1).progress_percent })) }));
    if (cases.some(c => !c.done)) await delay(pollIntervalMs);
  }
  for (const failed of cases.filter(c => c.mode === 'failure')) assert.equal((await call([failed.kind, 'status', failed.id], 0, failed.projectRoot)).status, 'failed');
  const audit = [];
  for (const projectRoot of new Set(cases.map(item => item.projectRoot))) {
    const result = await call(['doctor'], 0, projectRoot);
    assert.equal(result.valid, true);
    audit.push(result);
  }
  const report = { passed: true, run_id: runId, project_root: root, cli: executable, started_at: new Date(began).toISOString(), ended_at: new Date().toISOString(),
    actual_elapsed_seconds: (Date.now() - began) / 1000, uses_real_waits: true, injected_clock: false, default_config_unchanged: true,
    audit, cases: cases.map(({ args, recoverySettings, ...item }) => item), cli_calls: sequence };
  await writeFile(path.join(evidence, 'summary.json'), `${JSON.stringify(report, null, 2)}\n`);
  console.log(JSON.stringify({ passed: true, summary: path.join(evidence, 'summary.json'), actual_elapsed_seconds: report.actual_elapsed_seconds, tasks: cases.length, cli_calls: sequence }));
} catch (error) {
  await writeFile(path.join(evidence, 'failure.json'), `${JSON.stringify({ passed: false, message: error.message, stack: error.stack, cases }, null, 2)}\n`);
  console.error(error);
  process.exitCode = 1;
} finally {
  await rm(scenarios, { recursive: true, force: true });
}
