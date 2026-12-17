import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

export function checkCli({ command = 'dev_sim', env = process.env, nodeVersion = process.versions.node } = {}) {
  const base = { command, node_version: nodeVersion, minimum_cli_version: '0.2.2' };
  if (Number(nodeVersion.split('.')[0]) < 22) return { ...base, status: 'incompatible', message: 'Node.js 22 or newer is required.', exit_code: 2 };
  const result = spawnSync(command, ['--version', '--json'], { encoding: 'utf8', env, timeout: 10000, maxBuffer: 1024 * 1024, shell: false });
  if (result.error?.code === 'ENOENT') return { ...base, status: 'missing', message: 'dev_sim is not installed or is absent from PATH; read references/setup.md.', exit_code: 2 };
  if (result.error || result.status !== 0) return { ...base, status: 'error', message: `CLI version check failed: ${result.error?.code ?? `exit ${result.status}`}`, exit_code: 3 };
  let version;
  try { version = JSON.parse(result.stdout).version; } catch { /* report malformed output below */ }
  const match = typeof version === 'string' ? /^(\d+)\.(\d+)\.(\d+)$/.exec(version) : null;
  if (!match) return { ...base, status: 'error', message: 'CLI did not return a valid JSON version.', exit_code: 3 };
  if (Number(match[1]) === 0 && (Number(match[2]) < 2 || (Number(match[2]) === 2 && Number(match[3]) < 2))) return { ...base, version, status: 'incompatible', message: 'Install dev_sim 0.2.2 or newer from a known checkout or tarball.', exit_code: 2 };
  return { ...base, version, status: 'ready', exit_code: 0 };
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const args = process.argv.slice(2);
  const valid = args.length === 0 || (args.length === 2 && args[0] === '--cli' && args[1].trim());
  const result = valid ? checkCli({ command: args[1] ?? 'dev_sim' }) : { status: 'error', message: 'Usage: node check_cli.mjs [--cli /path/to/dev_sim]', exit_code: 3 };
  process.stdout.write(`${JSON.stringify(result)}\n`);
  process.exitCode = result.exit_code;
}
