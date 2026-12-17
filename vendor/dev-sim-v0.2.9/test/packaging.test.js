import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { execFile } from 'node:child_process';
import { promisify } from 'node:util';
import { fixture, fastConfig, writeConfig } from './helpers.js';

const invoke = promisify(execFile);

test('packed npm artifact installs offline and its executable runs from another project', async t => {
  const temporary = await fixture(t, { git: false });
  const repository = fileURLToPath(new URL('..', import.meta.url));
  const packed = await invoke('npm', ['pack', '--ignore-scripts', '--pack-destination', temporary, '--json'], { cwd: repository, timeout: 15000 });
  const manifest = JSON.parse(packed.stdout)[0];
  assert.ok(manifest.files.some(file => file.path === 'bin/dev_sim.js' && file.mode === 0o755));
  assert.ok(manifest.files.some(file => file.path === 'src/errors.js'));
  assert.ok(manifest.files.some(file => file.path === 'src/snapshot.js'));
  for (const file of ['SKILL.md', 'agents/openai.yaml', 'scripts/check_cli.mjs', ...['setup', 'tasks', 'snapshot', 'compile', 'deploy', 'test', 'ab', 'cd', 'skill-install'].map(name => `references/${name}.md`)]) {
    assert.ok(manifest.files.some(item => item.path === `skills/dev-sim/${file}`), `Package omitted ${file}`);
  }
  assert.equal(manifest.files.some(file => file.path.startsWith('.dev_sim')), false);
  assert.equal(manifest.files.some(file => file.path === 'examples/fast.config.json'), false);
  const install = path.join(temporary, 'installed cli');
  const project = path.join(temporary, 'sample project');
  await mkdir(install);
  await mkdir(project);
  await writeConfig(project, fastConfig());
  await invoke('npm', ['install', '--offline', '--ignore-scripts', '--no-audit', '--no-fund', '--prefix', install, path.join(temporary, manifest.filename)], { cwd: temporary, timeout: 15000 });
  const executable = path.join(install, 'node_modules/.bin/dev_sim');
  const run = async args => JSON.parse((await invoke(executable, [...args, '--json'], { cwd: project, timeout: 10000 })).stdout);
  assert.equal((await run(['--version'])).version, '0.2.9');
  const created = await run(['compile', 'create', '--repo', 'demo', '--ref', 'main']);
  assert.equal((await run(['compile', 'status', created.id])).status, 'queued');
  assert.ok(created.duration_seconds >= 1800 && created.duration_seconds <= 3000);
  assert.equal(Date.parse(created.estimated_finish_at) - Date.parse(created.created_at), created.duration_seconds * 1000);
  const audit = await run(['doctor']);
  assert.equal(audit.project_root, project);
  assert.equal(audit.task_count, 1);
  await writeFile(path.join(project, 'snapshot-input.txt'), 'packaged snapshot input');
  const snapshot = await run(['snapshot', 'snapshot-input.txt', '--manifest']);
  const entry = { path: 'snapshot-input.txt', type: 'file', sha256: createHash('sha256').update('packaged snapshot input').digest('hex') };
  assert.deepEqual(snapshot.manifest, [entry]);
  assert.equal(snapshot.snapshot_id, createHash('sha256').update(`dev_sim.snapshot/v1\n${JSON.stringify([entry])}`).digest('hex'));
  const installed = await run(['skill', 'install', '--agent', 'all']);
  assert.equal(installed.installations.length, 3);
  assert.equal(installed.installations.find(i => i.agent === 'codex').path, path.join(project, '.codex/skills/dev-sim'));
  for (const item of installed.installations) {
    assert.equal(item.status, 'installed');
    assert.match(await readFile(path.join(item.path, 'SKILL.md'), 'utf8'), /name: dev-sim/);
    for (const file of ['SKILL.md', 'agents/openai.yaml', ...['setup', 'tasks', 'snapshot', 'compile', 'deploy', 'test', 'ab', 'cd', 'skill-install'].map(name => `references/${name}.md`)]) {
      const text = await readFile(path.join(item.path, file), 'utf8');
      assert.doesNotMatch(text, /加速|--time-scale|time_scale|duration_seconds|failure_probability|失败率|失败概率|--config|config show|dev_sim init|\.dev_sim\/config/);
      assert.doesNotMatch(text, /模拟|\bmock\b|simulat(?:ion|ed|or)|sim:\/\//i);
    }
    const script = path.join(item.path, 'scripts/check_cli.mjs');
    const checked = JSON.parse((await invoke(process.execPath, [script, '--cli', executable], { cwd: project })).stdout);
    assert.equal(checked.status, 'ready');
  }
  assert.ok((await run(['skill', 'status'])).installations.every(i => i.state === 'current'));
});
