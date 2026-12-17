import * as nodeFs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createHash, randomUUID } from 'node:crypto';
import { VERSION } from './version.js';
import { SimError, invalid, isObject } from './errors.js';

export const SKILL_NAME = 'dev-sim';
export const BUNDLE_DIR = fileURLToPath(new URL('../skills/dev-sim', import.meta.url));
export const AGENTS = {
  codex: '.codex/skills',
  'claude-code': '.claude/skills',
  traex: '.trae/skills',
};
const PRIMARY_AGENTS = ['codex', 'claude-code', 'traex'];
const ALIASES = { claude: 'claude-code', trae: 'traex', traecli: 'traex', 'codex-legacy': 'codex' };
const MANIFEST = '.dev-sim-install.json';
const digest = value => createHash('sha256').update(value).digest('hex');

export function selectAgents(value) {
  if (typeof value !== 'string' || !value.trim()) invalid('--agent is required: codex, claude-code, traex, or all');
  const values = value.split(',').map(v => v.trim());
  if (values.includes('all')) {
    if (values.length !== 1) invalid('--agent all cannot be combined with other names');
    return [...PRIMARY_AGENTS];
  }
  return [...new Set(values.map(v => {
    const agent = Object.hasOwn(ALIASES, v) ? ALIASES[v] : v;
    if (!Object.hasOwn(AGENTS, agent)) invalid(`Unsupported agent '${v}'; use ${Object.keys(AGENTS).join(', ')}, or all`);
    return agent;
  }))];
}

async function statMaybe(fs, file) {
  try { return await fs.lstat(file); } catch (error) { if (error.code === 'ENOENT') return null; throw error; }
}

// Refuse symlinks throughout the managed subtree, including the destination's
// ancestors. A force update must never follow a link outside the project.
async function checkPath(fs, root, relative, create = false) {
  let current = root;
  for (const piece of relative.split('/')) {
    current = path.join(current, piece);
    if (create) {
      try { await fs.mkdir(current); } catch (error) { if (error.code !== 'EEXIST') throw error; }
    }
    const info = await statMaybe(fs, current);
    if (info && (info.isSymbolicLink() || !info.isDirectory())) {
      throw new SimError('CONFLICT', `Skill path must be a real directory, not a symlink or file: ${current}`);
    }
  }
  return current;
}

async function readTree(fs, root, relative = '') {
  const files = {};
  const entries = await fs.readdir(path.join(root, relative), { withFileTypes: true });
  for (const entry of entries.sort((a, b) => a.name.localeCompare(b.name))) {
    const name = relative ? `${relative}/${entry.name}` : entry.name;
    if (entry.isSymbolicLink()) throw new SimError('CONFLICT', `Skill contains a symlink: ${path.join(root, name)}`);
    if (entry.isDirectory()) Object.assign(files, await readTree(fs, root, name));
    else if (entry.isFile()) files[name] = await fs.readFile(path.join(root, name));
    else throw new SimError('CONFLICT', `Skill contains an unsupported file: ${path.join(root, name)}`);
  }
  return files;
}

function hashes(files) {
  return Object.fromEntries(Object.keys(files).filter(name => name !== MANIFEST).sort().map(name => [name, digest(files[name])]));
}

const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

async function inspect(fs, destination, expected) {
  if (!await statMaybe(fs, destination)) return { state: 'missing' };
  const files = await readTree(fs, destination);
  const actual = hashes(files);
  if (same(actual, expected)) return { state: 'current' };
  let manifest;
  try { manifest = JSON.parse(files[MANIFEST]?.toString('utf8') ?? 'null'); } catch { manifest = null; }
  if (isObject(manifest) && manifest.schema_version === 1 && manifest.skill === SKILL_NAME && isObject(manifest.files)) {
    const saved = Object.fromEntries(Object.keys(manifest.files).sort().map(name => [name, manifest.files[name]]));
    if (same(actual, saved)) return { state: 'outdated', previous_version: manifest.package_version };
  }
  return { state: 'modified' };
}

async function loadBundle(fs, bundleDir) {
  const files = await readTree(fs, bundleDir);
  if (!files['SKILL.md'] || !files['scripts/check_cli.mjs']) throw new SimError('DATA_ERROR', `Incomplete bundled skill: ${bundleDir}`);
  const expected = hashes(files);
  return { files, expected, hash: digest(JSON.stringify(expected)) };
}

export function skillCatalog() {
  return { skill: SKILL_NAME, package_version: VERSION, agents: Object.entries(AGENTS).map(([agent, directory]) => ({ agent, directory: `${directory}/${SKILL_NAME}`, included_in_all: PRIMARY_AGENTS.includes(agent) })) };
}

export async function skillStatus({ projectRoot, agent = 'all', bundleDir = BUNDLE_DIR, fs = nodeFs }) {
  const agents = selectAgents(agent);
  const root = await fs.realpath(projectRoot);
  const bundle = await loadBundle(fs, bundleDir);
  const installations = [];
  for (const name of agents) {
    const destination = await checkPath(fs, root, `${AGENTS[name]}/${SKILL_NAME}`);
    installations.push({ agent: name, path: destination, ...await inspect(fs, destination, bundle.expected) });
  }
  return { skill: SKILL_NAME, package_version: VERSION, project_root: root, bundle_hash: bundle.hash, installations };
}

export async function installSkill({ projectRoot, agent, force = false, bundleDir = BUNDLE_DIR, fs = nodeFs }) {
  const agents = selectAgents(agent);
  const root = await fs.realpath(projectRoot);
  const bundle = await loadBundle(fs, bundleDir);
  // A short, project-scoped lock serializes replacement and rollback across CLI
  // processes. It never locks simulated task operations.
  const data = await checkPath(fs, root, '.dev_sim_data', true);
  const lockPath = path.join(data, 'skill-install.lock');
  let lock;
  try { lock = await fs.open(lockPath, 'wx', 0o600); } catch (error) {
    if (error.code === 'EEXIST') throw new SimError('CONFLICT', `Another skill installation holds ${lockPath}; retry after it finishes. If it crashed, verify the recorded PID has exited before removing this lock.`);
    throw error;
  }
  const changes = [];
  let committed = false;
  try {
    await lock.writeFile(`${JSON.stringify({ pid: process.pid, created_at: new Date().toISOString() })}\n`);
    const plans = [];
    // Check every requested destination before replacing any existing skill.
    for (const name of agents) {
      const destination = await checkPath(fs, root, `${AGENTS[name]}/${SKILL_NAME}`);
      const current = await inspect(fs, destination, bundle.expected);
      if (current.state === 'modified' && !force) throw new SimError('CONFLICT', `Skill differs from its installed version: ${destination}; preserve local edits or use --force to replace this skill directory`);
      plans.push({ name, destination, current });
    }
    for (const plan of plans) {
      if (plan.current.state === 'current') continue;
      const parent = await checkPath(fs, root, AGENTS[plan.name], true);
      const staging = path.join(parent, `.dev-sim-stage-${randomUUID()}`);
      const backup = path.join(parent, `.dev-sim-backup-${randomUUID()}`);
      const change = { ...plan, staging, backup, backedUp: false, published: false };
      changes.push(change);
      await fs.mkdir(staging);
      for (const [relative, bytes] of Object.entries(bundle.files)) {
        await fs.mkdir(path.dirname(path.join(staging, relative)), { recursive: true });
        await fs.writeFile(path.join(staging, relative), bytes, { flag: 'wx', mode: 0o644 });
      }
      const manifest = { schema_version: 1, skill: SKILL_NAME, package_version: VERSION, files: bundle.expected, bundle_hash: bundle.hash };
      await fs.writeFile(path.join(staging, MANIFEST), `${JSON.stringify(manifest, null, 2)}\n`, { flag: 'wx', mode: 0o644 });
      if (plan.current.state !== 'missing') { await fs.rename(plan.destination, backup); change.backedUp = true; }
      await fs.rename(staging, plan.destination);
      change.published = true;
    }
    committed = true;
    for (const change of changes) if (change.backedUp) await fs.rm(change.backup, { recursive: true });
    return {
      skill: SKILL_NAME, package_version: VERSION, project_root: root, bundle_hash: bundle.hash,
      installations: plans.map(p => ({ agent: p.name, path: p.destination, status: p.current.state === 'current' ? 'unchanged' : p.current.state === 'missing' ? 'installed' : 'updated' })),
    };
  } catch (error) {
    if (!committed) {
      const failures = [];
      for (const change of [...changes].reverse()) {
        try {
          if (change.published) await fs.rm(change.destination, { recursive: true });
          if (change.backedUp) await fs.rename(change.backup, change.destination);
        } catch (rollbackError) { failures.push({ path: change.destination, backup: change.backup, message: rollbackError.message }); }
      }
      if (failures.length) throw new SimError('IO_ERROR', `Skill installation failed: ${error.message}; some destinations need recovery from the backups`, { recovery: failures });
    }
    throw error;
  } finally {
    try {
      for (const change of changes) await fs.rm(change.staging, { recursive: true, force: true });
    } finally {
      await lock.close();
      await fs.unlink(lockPath);
    }
  }
}
