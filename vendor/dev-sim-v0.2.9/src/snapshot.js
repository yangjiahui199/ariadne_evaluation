import { createHash } from 'node:crypto';
import { constants } from 'node:fs';
import { lstat, open, readdir, readlink, realpath } from 'node:fs/promises';
import path from 'node:path';
import { SimError, invalid } from './errors.js';

const version = 1;
const ignoredNames = new Set(['.git', '.dev_sim', '.dev_sim_data']);

function relativePath(root, input) {
  if (typeof input !== 'string' || !input || input.includes('\0')) invalid('Snapshot paths must be nonempty file or directory paths');
  const relative = path.relative(root, path.resolve(root, input));
  if (relative === '..' || relative.startsWith(`..${path.sep}`) || path.isAbsolute(relative)) {
    invalid(`Snapshot path is outside --project-root: ${input}`);
  }
  return relative.split(path.sep).join('/');
}

async function inspect(file, relative) {
  try { return await lstat(file, { bigint: true }); } catch (error) {
    if (error.code === 'ENOENT' || error.code === 'ENOTDIR') throw new SimError('NOT_FOUND', `Snapshot path not found: ${relative || '.'}`);
    throw error;
  }
}

function sameRevision(a, b) {
  return a.dev === b.dev && a.ino === b.ino && a.size === b.size && a.mtimeNs === b.mtimeNs && a.ctimeNs === b.ctimeNs;
}

function changed(relative) {
  throw new SimError('CONFLICT', `Path changed while taking snapshot: ${relative}. Retry after writes have finished.`);
}

async function hashFile(file, relative, before) {
  // Do not follow a link or block on a pipe that has replaced a file since lstat.
  const handle = await open(file, constants.O_RDONLY | (constants.O_NOFOLLOW ?? 0) | (constants.O_NONBLOCK ?? 0));
  try {
    const initial = await handle.stat({ bigint: true });
    if (!initial.isFile() || !sameRevision(before, initial)) changed(relative);
    const hash = createHash('sha256');
    for await (const chunk of handle.createReadStream({ autoClose: false })) hash.update(chunk);
    if (!sameRevision(initial, await handle.stat({ bigint: true })) || !sameRevision(initial, await inspect(file, relative))) changed(relative);
    return hash.digest('hex');
  } finally {
    await handle.close();
  }
}

export async function createSnapshot({ cwd, projectRoot = '.', paths, exclude = [], manifest = false }) {
  if (!paths.length) invalid('Provide at least one snapshot path (use . for the whole project)');
  const requestedRoot = path.resolve(cwd, projectRoot);
  let root;
  try { root = await realpath(requestedRoot); } catch (error) {
    if (error.code === 'ENOENT' || error.code === 'ENOTDIR') throw new SimError('NOT_FOUND', `Snapshot project root not found: ${projectRoot}`);
    throw error;
  }
  if (!(await inspect(root, '.')).isDirectory()) invalid('--project-root must refer to a directory');

  const inputs = paths.map(input => relativePath(requestedRoot, input));
  const excludes = exclude.map(input => relativePath(requestedRoot, input));
  const ignored = relative => relative.split('/').some(name => ignoredNames.has(name)) ||
    excludes.some(item => item === '' || relative === item || relative.startsWith(`${item}/`));
  const visited = new Set();
  const entries = [];

  async function scan(relative) {
    if (visited.has(relative) || ignored(relative)) return;
    visited.add(relative);
    const file = path.join(root, relative);
    const info = await inspect(file, relative);
    if (info.isDirectory()) {
      for (const child of await readdir(file)) await scan(relative ? `${relative}/${child}` : child);
    } else if (info.isFile()) {
      entries.push({ path: relative, type: 'file', sha256: await hashFile(file, relative, info) });
    } else if (info.isSymbolicLink()) {
      const target = await readlink(file, { encoding: 'buffer' });
      if (!sameRevision(info, await inspect(file, relative))) changed(relative);
      entries.push({ path: relative, type: 'symlink', sha256: createHash('sha256').update(target).digest('hex') });
    } else {
      invalid(`Unsupported snapshot path type: ${relative}`);
    }
  }

  for (const input of inputs) {
    if (ignored(input)) continue;
    // Explicit paths must not traverse a symlink, just like a directory scan.
    const parts = input.split('/');
    for (let i = 1; i < parts.length; i++) {
      const parent = parts.slice(0, i).join('/');
      if ((await inspect(path.join(root, parent), parent)).isSymbolicLink()) invalid(`Snapshot paths cannot traverse a symlink: ${parent}`);
    }
    await scan(input);
  }
  entries.sort((a, b) => a.path < b.path ? -1 : a.path > b.path ? 1 : 0);
  const snapshot_id = createHash('sha256').update(`dev_sim.snapshot/v${version}\n`).update(JSON.stringify(entries)).digest('hex');
  return { version, algorithm: 'sha256', snapshot_id, entry_count: entries.length, ...(manifest ? { manifest: entries } : {}) };
}
