import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { mkdir, readdir, rename, rm, symlink, utimes, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { cli, fixture } from './helpers.js';

async function snapshot(root, ...args) {
  const result = await cli(root, ['snapshot', ...args]);
  assert.equal(result.code, 0, result.stderr);
  return result.data;
}

const sha256 = value => createHash('sha256').update(value).digest('hex');

test('snapshot hashes explicit files and recursive directories without Git or writing state', async t => {
  const root = await fixture(t, { git: false });
  await mkdir(path.join(root, 'src/deep'), { recursive: true });
  await writeFile(path.join(root, 'src/deep/main.js'), 'original');
  await writeFile(path.join(root, '.bazelrc'), 'build --color=no');
  const manifest = [
    { path: '.bazelrc', type: 'file', sha256: sha256('build --color=no') },
    { path: 'src/deep/main.js', type: 'file', sha256: sha256('original') },
  ];
  const expected = {
    version: 1,
    algorithm: 'sha256',
    snapshot_id: sha256(`dev_sim.snapshot/v1\n${JSON.stringify(manifest)}`),
    entry_count: 2,
    manifest,
  };
  assert.deepEqual(await snapshot(root, 'src', '.bazelrc', '--manifest'), expected);
  assert.deepEqual(await snapshot(root, '.bazelrc', path.join(root, 'src'), 'src/deep/main.js', 'src', '--manifest'), expected);
  assert.deepEqual(await snapshot(path.join(root, 'src'), 'src', '.bazelrc', '--project-root', '..', '--manifest'), expected);
  const { manifest: omitted, ...summary } = expected;
  assert.deepEqual(await snapshot(root, 'src', '.bazelrc'), summary);
  assert.equal((await cli(root, ['snapshot', 'src', '.bazelrc'], { json: false })).stdout.trim(), expected.snapshot_id);
  const plainManifest = await cli(root, ['snapshot', 'src', '.bazelrc', '--manifest'], { json: false });
  assert.equal(plainManifest.code, 0, plainManifest.stderr);
  assert.deepEqual(JSON.parse(plainManifest.stdout), expected);
  assert.deepEqual((await readdir(root)).sort(), ['.bazelrc', 'src']);
});

test('snapshot detects local changes and renames but ignores file timestamps and absolute workspace location', async t => {
  const root = await fixture(t, { git: false });
  const copy = await fixture(t, { git: false });
  const source = path.join(root, 'source.js');
  const contents = Buffer.alloc(256 * 1024, 0x61);
  await writeFile(source, contents);
  await writeFile(path.join(copy, 'source.js'), contents);
  const first = await snapshot(root, '.');
  assert.deepEqual(await snapshot(copy, '.'), first);
  await utimes(source, 1, 1);
  assert.deepEqual(await snapshot(root, '.'), first);
  await writeFile(source, Buffer.alloc(contents.length, 0x62));
  assert.notEqual((await snapshot(root, '.')).snapshot_id, first.snapshot_id);
  await writeFile(source, contents);
  await rename(source, path.join(root, 'renamed.js'));
  const renamed = await snapshot(root, '.');
  assert.notEqual(renamed.snapshot_id, first.snapshot_id);
  await writeFile(path.join(root, 'added.js'), 'new file');
  const added = await snapshot(root, '.');
  assert.equal(added.entry_count, 2);
  assert.notEqual(added.snapshot_id, renamed.snapshot_id);
  await rm(path.join(root, 'added.js'));
  assert.deepEqual(await snapshot(root, '.'), renamed);
  await rm(path.join(root, 'renamed.js'));
  assert.equal((await snapshot(root, '.')).entry_count, 0);
});

test('snapshot excludes explicitly selected paths and runtime internals, not hidden files in general', async t => {
  const root = await fixture(t);
  for (const dir of ['.dev_sim_data', '.ariadne', 'artifacts', 'src/tests']) await mkdir(path.join(root, dir), { recursive: true });
  for (const file of ['.git/HEAD', '.dev_sim_data/state.json', '.ariadne/notes', 'artifacts/report.json', 'src/tests/example.js', 'src/.config', 'src/main.js']) {
    await writeFile(path.join(root, file), file);
  }
  const result = await snapshot(root, '.', '--exclude', 'artifacts', '--exclude=src/tests', '--exclude', '.ariadne', '--manifest');
  assert.deepEqual(result.manifest.map(entry => entry.path), ['src/.config', 'src/main.js']);
  assert.deepEqual(result, await snapshot(root, 'src', '--exclude', 'src/tests', '--manifest'));
  assert.notEqual(result.snapshot_id, (await snapshot(root, 'src')).snapshot_id);
});

test('snapshot records symlink text, never traversing a symlink target', { skip: process.platform === 'win32' }, async t => {
  const root = await fixture(t, { git: false });
  const target = await fixture(t, { git: false });
  await writeFile(path.join(target, 'external.js'), 'outside snapshot');
  await symlink(target, path.join(root, 'link'));
  const expected = await snapshot(root, '.', '--manifest');
  assert.deepEqual(expected.manifest, [{ path: 'link', type: 'symlink', sha256: sha256(target) }]);
  await writeFile(path.join(target, 'external.js'), 'changed target file');
  assert.deepEqual(await snapshot(root, '.', '--manifest'), expected);
  const throughLink = await cli(root, ['snapshot', 'link/external.js']);
  assert.equal(throughLink.code, 2);
  assert.match(throughLink.data.error.message, /cannot traverse a symlink/);
});

test('snapshot validates selections and does not read simulator configuration', async t => {
  const root = await fixture(t, { git: false });
  await mkdir(path.join(root, '.dev_sim'));
  await writeFile(path.join(root, '.dev_sim/config.json'), 'invalid config');
  await writeFile(path.join(root, 'source.js'), 'file');
  assert.equal((await snapshot(root, 'source.js')).entry_count, 1);
  assert.deepEqual((await snapshot(root, '.', '--manifest')).manifest.map(entry => entry.path), ['source.js']);
  assert.deepEqual((await snapshot(root, '.dev_sim/config.json', '--manifest')).manifest, []);
  for (const args of [[], ['../outside'], ['source.js', '--exclude', '../outside'], ['source.js', '--config', 'anything']]) {
    const result = await cli(root, ['snapshot', ...args]);
    assert.equal(result.code, 2, result.stderr);
    assert.equal(result.stdout, '');
  }
  assert.equal((await cli(root, ['snapshot', 'missing.js'])).code, 3);
  assert.equal((await cli(root, ['snapshot', 'source.js', '--project-root', 'missing'])).code, 3);
  assert.equal((await cli(root, ['snapshot', '.', '--project-root', 'source.js'])).code, 2);
  const help = await cli(root, ['snapshot', '--help'], { json: false });
  assert.equal(help.code, 0);
  assert.match(help.stdout, /dev_sim snapshot <path>\.\.\./);
});
