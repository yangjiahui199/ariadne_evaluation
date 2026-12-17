import test from 'node:test';
import assert from 'node:assert/strict';
import * as fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { promisify } from 'node:util';
import { execFile } from 'node:child_process';
import { BUNDLE_DIR, AGENTS, selectAgents, installSkill, skillStatus } from '../src/skills.js';
import { checkCli } from '../skills/dev-sim/scripts/check_cli.mjs';
import { fixture, writeConfig, fastConfig, cli } from './helpers.js';

const invoke = promisify(execFile);
const bin = fileURLToPath(new URL('../bin/dev_sim.js', import.meta.url));
const skillPath = (root, agent) => path.join(root, AGENTS[agent], 'dev-sim');

async function files(root, prefix = '') {
  const result = {};
  for (const entry of await fs.readdir(path.join(root, prefix), { withFileTypes: true })) {
    const name = prefix ? `${prefix}/${entry.name}` : entry.name;
    if (entry.isDirectory()) Object.assign(result, await files(root, name));
    else result[name] = await fs.readFile(path.join(root, name), 'utf8');
  }
  return result;
}

test('agent mapping uses project conventions, supports aliases and rejects ambiguous or invalid names', () => {
  assert.deepEqual(AGENTS, { codex: '.codex/skills', 'claude-code': '.claude/skills', traex: '.trae/skills' });
  assert.deepEqual(selectAgents('all'), ['codex', 'claude-code', 'traex']);
  assert.deepEqual(selectAgents('codex,claude,trae,traex,traecli'), ['codex', 'claude-code', 'traex']);
  assert.deepEqual(selectAgents('codex-legacy'), ['codex']);
  assert.deepEqual(selectAgents('codex,codex-legacy'), ['codex']);
  for (const value of [undefined, '', ' ', 'all,codex', 'codex,', '../outside', '__proto__', 'unknown']) {
    assert.throws(() => selectAgents(value), { code: 'VALIDATION_ERROR' });
  }
});

test('skill has a concise entry, valid metadata, complete local links and one reference per capability', async () => {
  const tree = await files(BUNDLE_DIR);
  const main = tree['SKILL.md'];
  assert.match(main, /^---\nname: dev-sim\ndescription: .+\n---\n/);
  assert.ok(main.split('\n').length < 100);
  assert.ok(main.includes('references/setup.md'));
  assert.ok(main.includes('references/tasks.md'));
  for (const capability of ['compile', 'deploy', 'test', 'ab', 'cd']) {
    assert.ok(main.includes(`references/${capability}.md`));
    assert.ok(tree[`references/${capability}.md`].includes(`dev_sim ${capability} create`));
  }
  assert.match(tree['agents/openai.yaml'], /\$dev-sim/);
  assert.ok(tree['references/setup.md'].includes('command -v dev_sim'));
  assert.ok(tree['references/setup.md'].includes('npm install --global --ignore-scripts'));
  for (const [name, text] of Object.entries(tree)) {
    assert.equal(/TODO|PLACEHOLDER/.test(text), false, name);
    if (!name.endsWith('.md')) continue;
    for (const match of text.matchAll(/\[[^\]]+\]\(([^)]+)\)/g)) {
      if (/^https?:/.test(match[1])) continue;
      const target = path.posix.normalize(path.posix.join(path.posix.dirname(name), match[1]));
      assert.ok(tree[target] !== undefined, `Broken link ${name} -> ${target}`);
    }
  }
});

test('install copies all skill resources, preserves other skills and is idempotent', async t => {
  const root = await fixture(t);
  const unrelated = path.join(root, '.claude/skills/existing');
  await fs.mkdir(unrelated, { recursive: true });
  await fs.writeFile(path.join(unrelated, 'SKILL.md'), 'keep me');
  const before = await skillStatus({ projectRoot: root });
  assert.ok(before.installations.every(i => i.state === 'missing'));
  await assert.rejects(fs.access(path.join(root, '.dev_sim_data')), { code: 'ENOENT' });
  const result = await installSkill({ projectRoot: root, agent: 'all' });
  assert.ok(result.installations.every(i => i.status === 'installed'));
  assert.equal(result.installations.find(i => i.agent === 'codex').path, path.join(root, '.codex/skills/dev-sim'));
  await assert.rejects(fs.access(path.join(root, '.agents')), { code: 'ENOENT' });
  const source = await files(BUNDLE_DIR);
  for (const { path: destination } of result.installations) {
    const actual = await files(destination);
    const manifest = JSON.parse(actual['.dev-sim-install.json']);
    delete actual['.dev-sim-install.json'];
    assert.deepEqual(actual, source);
    assert.equal(manifest.bundle_hash, result.bundle_hash);
  }
  assert.equal(await fs.readFile(path.join(unrelated, 'SKILL.md'), 'utf8'), 'keep me');
  const again = await installSkill({ projectRoot: root, agent: 'all' });
  assert.ok(again.installations.every(i => i.status === 'unchanged'));
  assert.ok((await skillStatus({ projectRoot: root })).installations.every(i => i.state === 'current'));
  await assert.rejects(fs.access(path.join(root, '.dev_sim_data/skill-install.lock')), { code: 'ENOENT' });
});

test('Codex installs into .codex, deduplicates its old alias, and leaves existing .agents content untouched', async t => {
  const root = await fixture(t);
  const shared = path.join(root, '.agents/skills/dev-sim');
  await fs.mkdir(shared, { recursive: true });
  await fs.writeFile(path.join(shared, 'SKILL.md'), 'Existing shared skill');
  const result = await cli(root, ['skill', 'install', '--agent', 'codex,codex-legacy']);
  assert.equal(result.code, 0, result.stderr);
  assert.equal(result.data.installations.length, 1);
  assert.equal(result.data.installations[0].agent, 'codex');
  assert.equal(result.data.installations[0].path, path.join(root, '.codex/skills/dev-sim'));
  assert.equal(await fs.readFile(path.join(shared, 'SKILL.md'), 'utf8'), 'Existing shared skill');
  const status = await cli(root, ['skill', 'status', '--agent', 'codex']);
  assert.equal(status.data.installations[0].state, 'current');
  const catalog = (await cli(root, ['skill', 'list'])).data;
  assert.equal(catalog.agents.find(a => a.agent === 'codex').directory, '.codex/skills/dev-sim');
  assert.equal(catalog.agents.some(a => a.directory.startsWith('.agents/')), false);
});

test('modified skill conflicts before any destination changes and force explicitly replaces it', async t => {
  const root = await fixture(t);
  await installSkill({ projectRoot: root, agent: 'claude-code' });
  const edited = path.join(skillPath(root, 'claude-code'), 'references/compile.md');
  await fs.appendFile(edited, '\nLocal edits to retain.\n');
  await fs.writeFile(path.join(skillPath(root, 'claude-code'), 'custom.txt'), 'my content');
  await assert.rejects(installSkill({ projectRoot: root, agent: 'all' }), { code: 'CONFLICT' });
  await assert.rejects(fs.access(skillPath(root, 'codex')), { code: 'ENOENT' });
  assert.ok((await fs.readFile(edited, 'utf8')).includes('Local edits'));
  assert.equal((await skillStatus({ projectRoot: root, agent: 'claude' })).installations[0].state, 'modified');
  const result = await installSkill({ projectRoot: root, agent: 'all', force: true });
  assert.equal(result.installations.find(i => i.agent === 'claude-code').status, 'updated');
  assert.equal((await fs.readFile(edited, 'utf8')).includes('Local edits'), false);
  await assert.rejects(fs.access(path.join(skillPath(root, 'claude-code'), 'custom.txt')), { code: 'ENOENT' });
});

test('an intact managed older bundle updates without force', async t => {
  const root = await fixture(t);
  const oldBundleRoot = await fixture(t, { git: false });
  const oldBundle = path.join(oldBundleRoot, 'bundle');
  await fs.cp(BUNDLE_DIR, oldBundle, { recursive: true });
  await fs.appendFile(path.join(oldBundle, 'references/compile.md'), '\nOlder bundle documentation.\n');
  await installSkill({ projectRoot: root, agent: 'codex', bundleDir: oldBundle });
  assert.equal((await skillStatus({ projectRoot: root, agent: 'codex' })).installations[0].state, 'outdated');
  assert.equal((await installSkill({ projectRoot: root, agent: 'codex' })).installations[0].status, 'updated');
  assert.equal((await skillStatus({ projectRoot: root, agent: 'codex' })).installations[0].state, 'current');
});

test('installer refuses symlink parents, targets and nested files even with force', async t => {
  const outside = await fixture(t);
  for (const variant of ['parent', 'target', 'inside', 'data']) {
    const root = await fixture(t);
    if (variant === 'parent') await fs.symlink(outside, path.join(root, '.codex'));
    if (variant === 'target') {
      await fs.mkdir(path.join(root, '.codex/skills'), { recursive: true });
      await fs.symlink(outside, skillPath(root, 'codex'));
    }
    if (variant === 'inside') {
      await installSkill({ projectRoot: root, agent: 'codex' });
      await fs.symlink(outside, path.join(skillPath(root, 'codex'), 'external'));
    }
    if (variant === 'data') await fs.symlink(outside, path.join(root, '.dev_sim_data'));
    await assert.rejects(installSkill({ projectRoot: root, agent: 'codex', force: true }), { code: 'CONFLICT' }, variant);
  }
  assert.deepEqual(await fs.readdir(outside), ['.git']);
});

test('installer rolls back earlier destinations and restores backups after publication failure', async t => {
  for (const existing of [false, true]) {
    const root = await fixture(t);
    if (existing) await installSkill({ projectRoot: root, agent: 'all' });
    const original = existing ? await files(skillPath(root, 'codex')) : null;
    const changedRoot = await fixture(t, { git: false });
    const bundle = path.join(changedRoot, 'bundle');
    await fs.cp(BUNDLE_DIR, bundle, { recursive: true });
    await fs.appendFile(path.join(bundle, 'references/cd.md'), '\nA new version.\n');
    const injectedFs = { ...fs, rename: async (from, to) => {
      if (from.includes('.dev-sim-stage-') && to === skillPath(root, 'claude-code')) throw Object.assign(new Error('Injected rename failure'), { code: 'EIO' });
      return fs.rename(from, to);
    } };
    await assert.rejects(installSkill({ projectRoot: root, agent: 'all', bundleDir: bundle, fs: injectedFs }), /Injected rename failure/);
    for (const agent of ['codex', 'claude-code', 'traex']) {
      if (existing) assert.deepEqual(await files(skillPath(root, agent)), original);
      else await assert.rejects(fs.access(skillPath(root, agent)), { code: 'ENOENT' });
    }
    await assert.rejects(fs.access(path.join(root, '.dev_sim_data/skill-install.lock')), { code: 'ENOENT' });
    assert.ok((await installSkill({ projectRoot: root, agent: 'all' })).installations.length === 3);
  }
});

test('CLI installation resolves nested and explicit projects, supports aliases, and ignores simulation config errors', async t => {
  const root = await fixture(t);
  const child = path.join(root, 'src/deep');
  await fs.mkdir(child, { recursive: true });
  await writeConfig(root, {});
  await fs.writeFile(path.join(root, '.dev_sim/config.json'), '{broken');
  const result = await cli(child, ['skill', 'install', '--agent', 'codex,claude,trae']);
  assert.equal(result.code, 0, result.stderr);
  assert.ok(result.data.installations.every(i => i.path.startsWith(root) && i.status === 'installed'));
  const elsewhere = await fixture(t);
  const status = await cli(elsewhere, ['skill', 'status', '--project-root', root]);
  assert.equal(status.code, 0);
  assert.ok(status.data.installations.every(i => i.state === 'current'));
  assert.equal((await cli(root, ['skill', 'install', '--agent', 'codex-legacy'])).data.installations[0].path, skillPath(root, 'codex'));
  for (const args of [
    ['skill', 'install'], ['skill', 'install', '--agent', 'unknown'], ['skill', 'status', '--force'],
    ['skill', 'install', '--agent', 'codex', '--config', 'x'], ['skill', 'list', '--agent', 'codex'], ['skill', 'install', 'extra'],
  ]) assert.equal((await cli(root, args)).code, 2, JSON.stringify(args));
});

test('concurrent CLI installers either finish safely or report a retryable lock conflict', async t => {
  const root = await fixture(t);
  const results = await Promise.all(Array.from({ length: 5 }, () => cli(root, ['skill', 'install', '--agent', 'all'])));
  assert.ok(results.some(r => r.code === 0));
  assert.ok(results.every(r => r.code === 0 || (r.code === 4 && r.data.error.message.includes('skill-install.lock'))));
  const retry = await cli(root, ['skill', 'install', '--agent', 'all']);
  assert.equal(retry.code, 0);
  assert.ok(retry.data.installations.every(i => i.status === 'unchanged'));
  assert.ok((await skillStatus({ projectRoot: root })).installations.every(i => i.state === 'current'));
});

test('bootstrap checks ready, missing, old, malformed, failing CLI and unsupported Node', async t => {
  const root = await fixture(t);
  assert.equal(checkCli({ command: bin }).status, 'ready');
  assert.equal(checkCli({ command: path.join(root, 'absent') }).status, 'missing');
  assert.equal(checkCli({ nodeVersion: '20.10.0', command: bin }).status, 'incompatible');
  for (const [output, code, expected] of [
    ['{"version":"0.1.0"}', 0, 'incompatible'], ['{"version":"0.2.0"}', 0, 'incompatible'], ['{"version":"0.2.1"}', 0, 'incompatible'], ['{"version":"0.2.2"}', 0, 'ready'], ['{"version":"0.3.0"}', 0, 'ready'], ['{"version":"1.0.0"}', 0, 'ready'],
    ['not-json', 0, 'error'], ['null', 0, 'error'], ['{"version":"0.2.0"}', 1, 'error'],
  ]) {
    const command = path.join(root, 'fake cli');
    await fs.writeFile(command, `#!${process.execPath}\nprocess.stdout.write(${JSON.stringify(output)}); process.exitCode=${code};\n`, { mode: 0o755 });
    const result = checkCli({ command });
    assert.equal(result.status, expected);
    assert.equal(result.exit_code, expected === 'ready' ? 0 : expected === 'incompatible' ? 2 : 3);
  }
  const script = path.join(BUNDLE_DIR, 'scripts/check_cli.mjs');
  assert.equal(JSON.parse((await invoke(process.execPath, [script, '--cli', bin])).stdout).status, 'ready');
  await assert.rejects(invoke(process.execPath, [script, '--unsupported']), error => error.code === 3 && JSON.parse(error.stdout).status === 'error');
  await assert.rejects(invoke(process.execPath, [script, '--cli', path.join(root, 'missing')]), error => error.code === 2 && JSON.parse(error.stdout).status === 'missing');
});

test('capability examples and common query/cancel commands in the skill execute successfully', async t => {
  const root = await fixture(t);
  await writeConfig(root, fastConfig());
  const localBin = path.join(root, 'bin');
  await fs.mkdir(localBin);
  await fs.symlink(bin, path.join(localBin, 'dev_sim'));
  const env = { ...process.env, PATH: `${localBin}${path.delimiter}${process.env.PATH}` };
  let compileId;
  for (const kind of ['compile', 'deploy', 'test', 'ab', 'cd']) {
    const doc = await fs.readFile(path.join(BUNDLE_DIR, 'references', `${kind}.md`), 'utf8');
    const blocks = [...doc.matchAll(/```bash\n([\s\S]*?)```/g)];
    assert.equal(blocks.length, 1);
    const { stdout } = await invoke('bash', ['-euc', blocks[0][1]], { cwd: root, env });
    const created = JSON.parse(stdout);
    assert.equal(created.kind, kind);
    assert.equal((await cli(root, [kind, 'get', created.id], { now: Date.parse(created.estimated_finish_at) })).data.status, 'succeeded');
    if (kind === 'compile') compileId = created.id;
  }
  const common = await fs.readFile(path.join(BUNDLE_DIR, 'references/tasks.md'), 'utf8');
  for (const block of common.matchAll(/```bash\n([\s\S]*?)```/g)) {
    const { stdout } = await invoke('bash', ['-euc', block[1]], { cwd: root, env: { ...env, TASK_ID: compileId } });
    for (const line of stdout.trim().split('\n')) assert.ok(JSON.parse(line));
  }
  const setup = await fs.readFile(path.join(BUNDLE_DIR, 'references/setup.md'), 'utf8');
  for (const block of setup.matchAll(/```bash\n([\s\S]*?)```/g)) {
    if (block[1].includes('npm install')) continue; // Offline package installation has a separate process test.
    await invoke('bash', ['-euc', block[1]], { cwd: root, env: { ...env, SKILL_DIR: BUNDLE_DIR } });
  }

});
