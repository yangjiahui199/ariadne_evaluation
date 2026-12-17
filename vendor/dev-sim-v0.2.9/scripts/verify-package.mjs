import { execFile } from 'node:child_process';
import { promisify } from 'node:util';
import { readFile, readdir } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import assert from 'node:assert/strict';

const root = fileURLToPath(new URL('..', import.meta.url));
const pkg = JSON.parse(await readFile(path.join(root, 'package.json'), 'utf8'));
assert.notEqual(pkg.private, true, 'Package is still marked private');
assert.equal(pkg.bin.dev_sim, 'bin/dev_sim.js');
assert.equal(new URL(pkg.publishConfig.registry).protocol, 'https:');
const { stdout } = await promisify(execFile)('npm', ['pack', '--dry-run', '--ignore-scripts', '--json'], { cwd: root, timeout: 30000 });
const manifest = JSON.parse(stdout)[0];
const paths = new Set(manifest.files.map(file => file.path));
async function requireTree(relative) {
  for (const entry of await readdir(path.join(root, relative), { withFileTypes: true })) {
    const name = `${relative}/${entry.name}`;
    if (entry.isDirectory()) await requireTree(name);
    else assert.ok(paths.has(name), `Package omitted ${name}`);
  }
}
await requireTree('src');
await requireTree('skills/dev-sim');
assert.ok(paths.has('bin/dev_sim.js'));
assert.equal(manifest.files.find(file => file.path === 'bin/dev_sim.js').mode, 0o755);
assert.ok(manifest.files.every(file => !/(^|\/)\.(git|dev_sim|dev_sim_data|npmrc)(\/|$)/.test(file.path)), 'Package includes private runtime/config files');
assert.equal(manifest.name, pkg.name);
assert.equal(manifest.version, pkg.version);
console.log(JSON.stringify({ valid: true, name: manifest.name, version: manifest.version, registry: pkg.publishConfig.registry, files: manifest.entryCount, unpacked_size: manifest.unpackedSize }));
