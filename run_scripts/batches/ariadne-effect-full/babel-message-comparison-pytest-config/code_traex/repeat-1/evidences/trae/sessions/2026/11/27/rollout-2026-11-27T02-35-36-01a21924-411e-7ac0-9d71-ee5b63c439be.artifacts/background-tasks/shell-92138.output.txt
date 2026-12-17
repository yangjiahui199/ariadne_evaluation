import { capability, validateParams } from './capabilities.js';
import { validateRequestId } from './engine.js';
import { isObject, SimError } from './errors.js';

export function validDate(value) {
  const time = typeof value === 'string' ? Date.parse(value) : NaN;
  return Number.isFinite(time) && new Date(time).toISOString() === value;
}

export function validateTaskRecord(task, kind, id, file) {
  const fail = () => { throw new SimError('DATA_ERROR', `Invalid task record: ${file}`); };
  const range = (x, min, max) => typeof x === 'number' && Number.isFinite(x) && x >= min && x <= max;
  if (!isObject(task) || task.schema_version !== 1 || task.id !== id || task.kind !== kind ||
      !validDate(task.created_at) || !isObject(task.parameters) || !isObject(task.simulation) ||
      !Array.isArray(task.stages) || task.stages.length !== capability(kind).stages.length) fail();
  try {
    validateParams(kind, task.parameters);
    if (task.request_id !== null) validateRequestId(task.request_id);
  } catch { fail(); }
  if (task.request_id === undefined) fail();
  const sim = task.simulation;
  if (!['succeeded', 'failed'].includes(sim.outcome) || !validDate(sim.starts_at) || !validDate(sim.finishes_at) ||
      !Number.isSafeInteger(sim.duration_seconds) || sim.duration_seconds < 1 ||
      !range(sim.time_scale, Number.MIN_VALUE, 1_000_000) || !range(sim.failure_probability, 0, 1) ||
      !isObject(sim.samples) || !range(sim.samples.duration, 0, 1 - Number.EPSILON) ||
      !range(sim.samples.outcome, 0, 1 - Number.EPSILON) ||
      (sim.samples.incident !== undefined && !range(sim.samples.incident, 0, 1 - Number.EPSILON)) ||
      sim.outcome !== (sim.samples.outcome < sim.failure_probability ? 'failed' : 'succeeded')) fail();
  const created = Date.parse(task.created_at);
  const start = Date.parse(sim.starts_at);
  const end = Date.parse(sim.finishes_at);
  if (!Number.isSafeInteger(sim.wall_duration_ms) || sim.wall_duration_ms < 1 ||
      sim.wall_duration_ms !== Math.max(1, Math.ceil(sim.duration_seconds * 1000 / sim.time_scale)) ||
      end - created !== sim.wall_duration_ms || start !== created + Math.floor(sim.wall_duration_ms * 0.05)) fail();
  let previous = start;
  let skipped = false;
  const active = [];
  for (const stage of task.stages) {
    if (!isObject(stage) || typeof stage.name !== 'string' || !stage.name || typeof stage.description !== 'string' ||
        !['succeeded', 'failed', 'skipped'].includes(stage.outcome)) fail();
    if (stage.outcome === 'skipped') {
      skipped = true;
      if (stage.starts_at !== null || stage.ends_at !== null) fail();
      continue;
    }
    if (skipped || !validDate(stage.starts_at) || !validDate(stage.ends_at) ||
        Date.parse(stage.starts_at) !== previous || Date.parse(stage.ends_at) < previous) fail();
    previous = Date.parse(stage.ends_at);
    active.push(stage);
  }
  if (!active.length || previous !== end || active.at(-1).outcome !== sim.outcome ||
      active.slice(0, -1).some(s => s.outcome !== 'succeeded') ||
      (sim.outcome === 'succeeded' && skipped)) fail();
  if (sim.outcome === 'failed') {
    if (!isObject(task.error) || typeof task.error.code !== 'string' || !task.error.code ||
        typeof task.error.message !== 'string' || !task.error.message || task.error.stage !== active.at(-1).name) fail();
  } else if (task.error !== null) fail();
  if (Object.hasOwn(task, 'runtime_incident')) {
    const incident = task.runtime_incident;
    if (sim.outcome !== 'failed' || !isObject(incident) || !validDate(incident.occurred_at) ||
        typeof incident.retryable !== 'boolean' ||
        Date.parse(incident.occurred_at) < Date.parse(active.at(-1).starts_at) || Date.parse(incident.occurred_at) >= end) fail();
  }
}

export function validateTimeline(timeline, task, file) {
  let last = Date.parse(task.created_at);
  const end = Date.parse(task.simulation.finishes_at);
  const stages = new Set(['queue', 'task', ...task.stages.map(s => s.name)]);
  let incidentLogs = 0;
  if (!Array.isArray(timeline) || timeline.length < 3 || !timeline.every((event, i) => {
    if (!isObject(event) || event.seq !== i + 1 || !validDate(event.timestamp) ||
        typeof event.message !== 'string' || !event.message || !stages.has(event.stage) ||
        !['info', 'warn', 'error'].includes(event.level)) return false;
    const time = Date.parse(event.timestamp);
    if (time < last || time > end) return false;
    if (task.runtime_incident && event.level === 'error' && event.stage === task.error.stage &&
        event.timestamp === task.runtime_incident.occurred_at) incidentLogs++;
    last = time;
    return true;
  }) || last !== end || (task.runtime_incident && incidentLogs !== 1)) {
    throw new SimError('DATA_ERROR', `Invalid timeline: ${file}`);
  }
}
