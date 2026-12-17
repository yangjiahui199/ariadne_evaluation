import { execFile } from 'node:child_process';
import { promisify } from 'node:util';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { createHash } from 'node:crypto';
import path from 'node:path';

const root = fileURLToPath(new URL('..', import.meta.url));
const pkg = JSON.parse(await readFile(path.join(root, 'package.json'), 'utf8'));
const directory = path.join(root, '.dev_sim_data/releases', pkg.version);
await mkdir(directory, { recursive: true });
const { stdout } = await promisify(execFile)('npm', ['pack', '--ignore-scripts', '--pack-destination', directory, '--json'], { cwd: root, timeout: 30000 });
const packed = JSON.parse(stdout)[0];
const tarball = path.join(directory, packed.filename);
const bytes = await readFile(tarball);
const manifest = { name: packed.name, version: packed.version, registry: pkg.publishConfig.registry, tarball,
  sha256: createHash('sha256').update(bytes).digest('hex'), integrity: packed.integrity, shasum: packed.shasum,
  created_at: new Date().toISOString(), published: false, package_files: packed.files };
await writeFile(path.join(directory, 'manifest.json'), `${JSON.stringify(manifest, null, 2)}\n`);
console.log(JSON.stringify(manifest));
