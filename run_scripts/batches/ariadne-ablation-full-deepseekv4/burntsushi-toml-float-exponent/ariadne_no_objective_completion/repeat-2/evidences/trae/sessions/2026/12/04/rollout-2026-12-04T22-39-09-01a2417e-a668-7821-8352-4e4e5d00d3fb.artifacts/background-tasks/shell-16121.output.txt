import { CAPABILITIES, KINDS, capability } from './capabilities.js';
import { resolveContext } from './config.js';
import { TaskStore } from './store.js';
import { SimError, invalid } from './errors.js';
import { VERSION } from './version.js';
import { installSkill, skillCatalog, skillStatus } from './skills.js';
import { auditProject } from './doctor.js';
import { createSnapshot } from './snapshot.js';

const GLOBAL = ['json', 'project-root', 'help', 'version'];
const BOOLEAN = new Set(['json', 'help', 'version', 'force', 'manifest']);
const SNAPSHOT_USAGE = 'dev_sim snapshot <path>... [--project-root <dir>] [--exclude <path>]... [--manifest] [--json]';
const ACTIONS = ['create', 'status', 'progress', 'metrics', 'get', 'details', 'logs', 'list', 'cancel'];

function parse(args) {
  const positionals = [];
  const options = {};
  for (let i = 0; i < args.length; i++) {
    let token = args[i];
    if (token === '-h') token = '--help';
    if (token === '-v') token = '--version';
    if (!token.startsWith('-')) { positionals.push(token); continue; }
    if (!token.startsWith('--') || token === '--') invalid(`Unexpected option '${token}'`);
    const equal = token.indexOf('=');
    const name = token.slice(2, equal === -1 ? undefined : equal);
    if (!/^[a-z][a-z-]*$/.test(name)) invalid(`Invalid option '${token}'`);
    if (name !== 'exclude' && Object.hasOwn(options, name)) invalid(`Duplicate option --${name}`);
    if (BOOLEAN.has(name)) {
      if (equal !== -1) invalid(`--${name} does not take a value`);
      options[name] = true;
      continue;
    }
    const value = equal === -1 ? args[++i] : token.slice(equal + 1);
    if (value === undefined || value.startsWith('--') || !value.trim()) invalid(`--${name} requires a value`);
    if (name === 'exclude') (options.exclude ??= []).push(value);
    else options[name] = value;
  }
  return { positionals, options };
}

function allowed(options, local = []) {
  for (const key of Object.keys(options)) {
    if (![...GLOBAL, ...local].includes(key)) invalid(`Unknown or inapplicable option --${key}`);
  }
}

function numeric(value, name, { fallback, integer = false, min = 0, max = Number.MAX_SAFE_INTEGER } = {}) {
  if (value === undefined) return fallback;
  if (!/^(?:\d+(?:\.\d+)?|\.\d+)(?:e[+-]?\d+)?$/i.test(value)) invalid(`--${name} must be a number`);
  const result = Number(value);
  if (!Number.isFinite(result) || result < min || result > max || (integer && !Number.isSafeInteger(result))) {
    invalid(`--${name} must be ${integer ? 'an integer' : 'a number'} between ${min} and ${max}`);
  }
  return result;
}

function taskIdentifier(positionals, options) {
  if (positionals.length > 3 || (positionals[2] !== undefined && options.id !== undefined)) invalid('Provide one task ID, either as a positional argument or --id');
  const id = positionals[2] ?? options.id;
  if (!id) invalid('A task ID is required');
  return id;
}

export function help(kind) {
  if (kind === 'snapshot') return [
    `Usage: ${SNAPSHOT_USAGE}`,
    '',
    'Hash explicit files and recursive directories. Paths are relative to the project root (default: current directory).',
    'Repeat --exclude to omit root-relative paths or subtrees. Use --manifest to include per-path hashes.',
    'No files or simulator state are written.',
  ].join('\n');
  const usage = KINDS.map(k => {
    const spec = CAPABILITIES[k];
    return `  dev_sim ${k} create ${spec.required.map(p => `--${p.replaceAll('_', '-')} <value>`).join(' ')}`;
  });
  const spec = kind === undefined ? null : capability(kind);
  return [
    `dev_sim - independent development platform task simulator (v${VERSION})`,
    '',
    'No code, tests, deployments, experiments, or releases are actually executed.',
    'Tasks advance with elapsed wall time; no background worker is needed.',
    '',
    'Setup:',
    '  dev_sim doctor                         Validate persisted task files',
    '  dev_sim skill list',
    '  dev_sim skill install --agent codex|claude-code|traex|all [--force]',
    '  dev_sim skill status [--agent <name[,name...]>]',
    '  Skill commands use project-local agent directories; --agent accepts comma-separated names.',
    '',
    'Read-only workspace snapshots:',
    `  ${SNAPSHOT_USAGE}`,
    '',
    'Create:',
    ...usage,
    '  Optional: compile --target; test --service; ab --traffic-percent (default 10);',
    '            cd --strategy canary|rolling|blue-green (default canary).',
    '  Every create accepts --request-id <key> for safe retries.',
    '',
    'Queries and cancellation (kind = compile | deploy | test | ab | cd):',
    '  dev_sim <kind> status <id>',
    '  dev_sim <kind> progress <id>',
    '  dev_sim <kind> metrics <id>             Current status, progress metrics, and observed errors',
    '  dev_sim <kind> get <id>                 Full details; alias: details',
    '  dev_sim <kind> logs <id> [--after <seq>] [--limit <1..1000>]',
    '  dev_sim <kind> list [--status <state>] [--offset <n>] [--limit <1..1000>]',
    '  dev_sim <kind> cancel <id> [--reason <text>]',
    '  You may use --id <id> instead of a positional ID.',
    '',
    'Global options (accepted anywhere):',
    '  --json                 JSON result on stdout; JSON errors on stderr',
    '  --project-root <path>  Explicit project root and data location',
    '  --help, -h             Show help',
    '  --version, -v          Show version',
    '',
    'Data: <project-root>/.dev_sim_data/tasks/<kind>/<id>/',
    'States: queued, running, succeeded, failed, canceled.',
    'Default durations: compile 30-50m, deploy 20-40m, test 30-50m, ab 2-4h, cd 10-15h.',
    ...(spec ? ['', `${kind}: ${spec.description}`] : []),
  ].join('\n');
}

function select(object, names) {
  return Object.fromEntries(names.map(name => [name, object[name]]));
}

function render(result) {
  if (result.help) return result.help;
  if (result.snapshot_id) return result.manifest ? JSON.stringify(result, null, 2) : result.snapshot_id;
  if (result.version) return result.version;
  if (result.entries) {
    const lines = result.entries.map(e => `${e.seq} ${e.timestamp} ${e.level.toUpperCase()} [${e.stage}] ${e.message}`);
    return [...lines, `status=${result.status} next_after=${result.next_after} has_more=${result.has_more}`].join('\n');
  }
  if (result.tasks) {
    return [...result.tasks.map(t => `${t.id}  ${t.status}  ${t.progress_percent}%  ${t.current_stage ?? '-'}  ${t.created_at}`),
      `total=${result.total} offset=${result.offset} has_more=${result.has_more}`].join('\n');
  }
  return JSON.stringify(result, null, 2);
}

export async function execute(args, { cwd = process.cwd() } = {}) {
  const { positionals, options } = parse(args);
  if (options.version) { allowed(options); return { version: VERSION }; }
  if (options.help || positionals.length === 0 || positionals[0] === 'help') {
    const kind = positionals[0] === 'help' ? positionals[1] : ['snapshot', ...KINDS].includes(positionals[0]) ? positionals[0] : undefined;
    return { help: help(kind) };
  }
  const [kind, action] = positionals;
  if (kind === 'snapshot') {
    allowed(options, ['exclude', 'manifest']);
    return createSnapshot({ cwd, projectRoot: options['project-root'], paths: positionals.slice(1), exclude: options.exclude, manifest: options.manifest });
  }
  const contextOptions = { cwd, projectRoot: options['project-root'] };
  if (kind === 'doctor') {
    allowed(options);
    if (positionals.length !== 1) invalid('Usage: dev_sim doctor [--project-root <path>] [--json]');
    const report = await auditProject(await resolveContext({ ...contextOptions, loadConfig: false }));
    if (!report.valid) throw new SimError('DATA_ERROR', 'Persisted task data failed validation', { report });
    return report;
  }
  if (kind === 'skill') {
    if (positionals.length !== 2 || !['install', 'status', 'list'].includes(action)) invalid('Usage: dev_sim skill install|status|list');
    allowed(options, action === 'install' ? ['agent', 'force'] : action === 'status' ? ['agent'] : []);
    if (action === 'list') return skillCatalog();
    const context = await resolveContext({ ...contextOptions, loadConfig: false });
    const input = { projectRoot: context.project_root, agent: options.agent, force: options.force === true };
    return action === 'install' ? installSkill(input) : skillStatus(input);
  }
  const spec = capability(kind);
  if (!ACTIONS.includes(action)) invalid(`Unknown ${kind} action '${action ?? ''}'; use ${ACTIONS.join(', ')}`);
  const createOptions = [...spec.required, ...Object.keys(spec.optional)].map(p => p.replaceAll('_', '-'));
  allowed(options, action === 'create' ? [...createOptions, 'request-id'] : action === 'list' ? ['status', 'offset', 'limit'] :
    action === 'logs' ? ['id', 'after', 'limit'] : action === 'cancel' ? ['id', 'reason'] : ['id']);
  if (['create', 'list'].includes(action) && positionals.length !== 2) invalid(`${kind} ${action} does not take positional arguments`);
  const id = ['create', 'list'].includes(action) ? undefined : taskIdentifier(positionals, options);
  const context = await resolveContext({ ...contextOptions, loadConfig: action === 'create' });
  const store = new TaskStore(context);
  if (action === 'create') {
    const parameters = {};
    for (const name of createOptions) {
      if (options[name] === undefined) continue;
      parameters[name.replaceAll('-', '_')] = name === 'traffic-percent' ? numeric(options[name], name, { min: Number.MIN_VALUE, max: 100 }) : options[name];
    }
    return store.create(kind, parameters, options['request-id']);
  }
  if (action === 'list') return store.list(kind, {
    status: options.status,
    offset: numeric(options.offset, 'offset', { fallback: 0, integer: true }),
    limit: numeric(options.limit, 'limit', { fallback: 100, integer: true, min: 1, max: 1000 }),
  });
  if (action === 'logs') return store.logs(kind, id, {
    after: numeric(options.after, 'after', { fallback: 0, integer: true }),
    limit: numeric(options.limit, 'limit', { fallback: 100, integer: true, min: 1, max: 1000 }),
  });
  if (action === 'cancel') return store.cancel(kind, id, options.reason);
  if (action === 'metrics') return store.metrics(kind, id);
  const task = await store.get(kind, id);
  if (action === 'status') return select(task, ['id', 'kind', 'status', 'created_at', 'started_at', 'finished_at']);
  if (action === 'progress') return select(task, ['id', 'kind', 'status', 'progress_percent', 'current_stage', 'duration_seconds', 'elapsed_seconds', 'remaining_seconds', 'estimated_finish_at']);
  return task;
}

export async function runCli(args, { stdout = process.stdout, stderr = process.stderr, cwd = process.cwd() } = {}) {
  const asJson = args.includes('--json');
  try {
    const result = await execute(args, { cwd });
    stdout.write(`${asJson ? JSON.stringify(result) : render(result)}\n`);
    return 0;
  } catch (error) {
    const known = error instanceof SimError;
    const payload = { code: known ? error.code : 'IO_ERROR', message: error.message, ...(error.details === undefined ? {} : { details: error.details }) };
    stderr.write(`${asJson ? JSON.stringify({ error: payload }) : `${payload.code}: ${payload.message}`}\n`);
    return ({ VALIDATION_ERROR: 2, CONFIG_ERROR: 2, NOT_FOUND: 3, CONFLICT: 4 })[payload.code] ?? 1;
  }
}
