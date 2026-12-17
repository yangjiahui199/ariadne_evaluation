import { readFile, stat, realpath } from 'node:fs/promises';
import path from 'node:path';
import { CAPABILITIES, KINDS } from './capabilities.js';
import { checkKeys, invalid, SimError } from './errors.js';

// Keep legacy settings readable, but schedule new CLI tasks at default timings.
// Only a source change can re-enable project timing overrides.
const ENABLE_TIMING_OVERRIDES = false;

export function defaultConfig() {
  return {
    version: 1,
    time_scale: 1,
    seed: null,
    capabilities: Object.fromEntries(KINDS.map(kind => [kind, {
      duration_seconds: { min: CAPABILITIES[kind].duration[0], max: CAPABILITIES[kind].duration[1] },
      failure_probability: 0,
    }])),
  };
}

export function validateConfig(input) {
  checkKeys(input, ['version', 'time_scale', 'seed', 'capabilities'], 'config');
  const config = defaultConfig();
  if (input.version !== undefined && input.version !== 1) invalid('config.version must be 1');
  if (ENABLE_TIMING_OVERRIDES && input.time_scale !== undefined) {
    if (typeof input.time_scale !== 'number' || !Number.isFinite(input.time_scale) || input.time_scale <= 0 || input.time_scale > 1_000_000) {
      invalid('config.time_scale must be greater than 0 and at most 1000000');
    }
    config.time_scale = input.time_scale;
  }
  if (input.seed !== undefined) {
    if (input.seed !== null && !(typeof input.seed === 'string' && input.seed.length <= 1024) && !Number.isSafeInteger(input.seed)) {
      invalid('config.seed must be null, a string (max 1024 characters), or a safe integer');
    }
    config.seed = input.seed;
  }
  if (input.capabilities !== undefined) {
    checkKeys(input.capabilities, KINDS, 'config.capabilities');
    for (const [kind, value] of Object.entries(input.capabilities)) {
      const prefix = `config.capabilities.${kind}`;
      checkKeys(value, ['duration_seconds', 'failure_probability'], prefix);
      if (value.failure_probability !== undefined) {
        const p = value.failure_probability;
        if (typeof p !== 'number' || !Number.isFinite(p) || p < 0 || p > 1) invalid(`${prefix}.failure_probability must be a number between 0 and 1`);
        config.capabilities[kind].failure_probability = p;
      }
      if (ENABLE_TIMING_OVERRIDES && value.duration_seconds !== undefined) {
        checkKeys(value.duration_seconds, ['min', 'max'], `${prefix}.duration_seconds`);
        const { min, max } = value.duration_seconds;
        if (!Number.isSafeInteger(min) || !Number.isSafeInteger(max) || min < 1 || max < min || max > 31_536_000) {
          invalid(`${prefix}.duration_seconds requires integer min/max: 1 <= min <= max <= 31536000`);
        }
        config.capabilities[kind].duration_seconds = { min, max };
      }
    }
  }
  return config;
}

async function exists(file) {
  try { await stat(file); return true; } catch (error) {
    if (error.code === 'ENOENT') return false;
    throw error;
  }
}

async function discoverRoot(current) {
  let dir = current;
  while (true) {
    if (await exists(path.join(dir, '.git'))) return dir;
    const parent = path.dirname(dir);
    if (parent === dir) return current;
    dir = parent;
  }
}

async function loadProjectConfig(root) {
  let content;
  try { content = await readFile(path.join(root, '.dev_sim', 'config.json'), 'utf8'); } catch (error) {
    if (error.code === 'ENOENT') return defaultConfig();
    throw new SimError('CONFIG_ERROR', 'Unable to load project execution settings');
  }
  try { return validateConfig(JSON.parse(content)); } catch (error) {
    if (error instanceof SyntaxError || error instanceof SimError) {
      throw new SimError('CONFIG_ERROR', 'Invalid project execution settings');
    }
    throw error;
  }
}

export async function resolveContext({ cwd = process.cwd(), projectRoot, loadConfig = true } = {}) {
  const current = await realpath(cwd);
  const root = projectRoot === undefined ? await discoverRoot(current) : await realpath(path.resolve(current, projectRoot));
  if (projectRoot !== undefined && !(await stat(root)).isDirectory()) invalid('--project-root must refer to a directory');
  return { project_root: root, data_dir: path.join(root, '.dev_sim_data'), config: loadConfig ? await loadProjectConfig(root) : defaultConfig() };
}
