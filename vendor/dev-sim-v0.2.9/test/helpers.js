import { mkdtemp, mkdir, writeFile, rm } from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { execFile } from 'node:child_process';
import { promisify } from 'node:util';
import { fileURLToPath } from 'node:url';
import { defaultConfig } from '../src/config.js';

export const PARAMS = {
  compile: { repo: 'example/service', ref: 'commit-a', target: 'server' },
  deploy: { service: 'example.api', artifact: 'artifact-1', env: 'staging' },
  test: { suite: 'functional', env: 'staging', service: 'example.api' },
  ab: { baseline: 'artifact-base', candidate: 'artifact-candidate', metric: 'p99_latency', env: 'experiment', traffic_percent: 10 },
  cd: { service: 'example.api', artifact: 'artifact-1', env: 'production', strategy: 'canary' },
};

export async function fixture(t, { git = true } = {}) {
  const root = await mkdtemp(path.join(os.tmpdir(), 'dev-sim-test-'));
  t.after(() => rm(root, { recursive: true, force: true }));
  if (git) await mkdir(path.join(root, '.git'));
  return root;
}

export async function writeConfig(root, config) {
  await mkdir(path.join(root, '.dev_sim'), { recursive: true });
  await writeFile(path.join(root, '.dev_sim/config.json'), `${JSON.stringify(config)}\n`);
}

export function fastConfig(probability = 0) {
  const config = defaultConfig();
  config.seed = 'functional-tests';
  config.time_scale = 1000;
  for (const settings of Object.values(config.capabilities)) {
    settings.duration_seconds = { min: 1, max: 1 };
    settings.failure_probability = probability;
  }
  return config;
}

const invoke = promisify(execFile);
const bin = fileURLToPath(new URL('../bin/dev_sim.js', import.meta.url));
export async function cli(cwd, args, { json = true, now } = {}) {
  // Freeze the clock in this test subprocess, not through a production CLI option.
  if (now !== undefined && !Number.isSafeInteger(now)) throw new TypeError('Expected an integer test timestamp');
  const nodeArgs = now === undefined ? [] : ['--import', `data:text/javascript,${encodeURIComponent(`Date.now = () => ${now};`)}`];
  try {
    const { stdout, stderr } = await invoke(process.execPath, [...nodeArgs, bin, ...args, ...(json ? ['--json'] : [])], { cwd, timeout: 15000, maxBuffer: 4 * 1024 * 1024 });
    return { code: 0, stdout, stderr, data: json ? JSON.parse(stdout) : stdout };
  } catch (error) {
    if (!Number.isInteger(error.code)) throw error;
    return { code: error.code, stdout: error.stdout, stderr: error.stderr, data: json ? JSON.parse(error.stderr) : error.stderr };
  }
}

export function createArgs(kind, parameters = PARAMS[kind]) {
  return [kind, 'create', ...Object.entries(parameters).flatMap(([key, value]) => [`--${key.replaceAll('_', '-')}`, String(value)])];
}
