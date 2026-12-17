import { createHash, randomBytes, randomUUID } from 'node:crypto';
import { capability, validateParams } from './capabilities.js';
import { invalid } from './errors.js';

export const STATUSES = ['queued', 'running', 'succeeded', 'failed', 'canceled'];
const iso = ms => new Date(ms).toISOString();

export function validateRequestId(value) {
  if (value !== undefined && (typeof value !== 'string' || !/^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$/.test(value))) {
    invalid('--request-id must contain 1-128 letters, digits, dots, underscores, colons, or hyphens and start with a letter or digit');
  }
  return value;
}

export function taskId(kind, requestId) {
  capability(kind);
  validateRequestId(requestId);
  const suffix = requestId === undefined
    ? randomUUID().replaceAll('-', '')
    : createHash('sha256').update(JSON.stringify([kind, requestId])).digest('hex').slice(0, 32);
  return `${kind}_${suffix}`;
}

export function samples(seed, kind, key) {
  // Independent draws avoid coupling failure selection to duration ranges.
  const source = seed === null ? randomBytes(32).toString('hex') : JSON.stringify([seed, kind, key]);
  const draw = label => createHash('sha256').update(`${source}:${label}`).digest().readUIntBE(0, 6) / 2 ** 48;
  return { duration: draw('duration'), outcome: draw('outcome'), incident: draw('incident') };
}

export function makeTask({ kind, parameters, config, requestId, id = taskId(kind, requestId), now = Date.now() }) {
  const spec = capability(kind);
  const params = validateParams(kind, parameters);
  validateRequestId(requestId);
  const settings = config.capabilities[kind];
  const draw = samples(config.seed, kind, requestId ?? id);
  const range = settings.duration_seconds;
  const duration = range.min + Math.floor(draw.duration * (range.max - range.min + 1));
  const wallDuration = config.time_scale === 1
    ? duration * 1000
    : Math.max(1, Math.ceil(duration * 1000 / config.time_scale));
  if (!Number.isSafeInteger(wallDuration) || !Number.isFinite(new Date(now + wallDuration).getTime())) {
    invalid('Unable to schedule task with the current execution settings');
  }
  const outcome = draw.outcome < settings.failure_probability ? 'failed' : 'succeeded';
  const queueMs = Math.floor(wallDuration * 0.05);
  const activeCount = outcome === 'failed' ? spec.failureStage + 1 : spec.stages.length;
  const stages = spec.stages.map(([name, description], index) => ({
    name,
    description,
    starts_at: index < activeCount ? iso(now + queueMs + Math.floor((wallDuration - queueMs) * index / activeCount)) : null,
    ends_at: index < activeCount ? iso(now + queueMs + Math.floor((wallDuration - queueMs) * (index + 1) / activeCount)) : null,
    outcome: index >= activeCount ? 'skipped' : outcome === 'failed' && index === activeCount - 1 ? 'failed' : 'succeeded',
  }));
  // CD strategy changes the visible normal flow but never schedules other tasks.
  if (kind === 'cd' && params.strategy !== 'canary') {
    stages[1].name = params.strategy === 'rolling' ? 'rolling_update' : 'prepare_green';
    stages[1].description = params.strategy === 'rolling' ? 'Roll out service instances in batches' : 'Prepare the green deployment';
    stages[2].description = params.strategy === 'rolling' ? 'Complete the rolling update' : 'Switch traffic to the green deployment';
  }
  const task = {
    schema_version: 1,
    id,
    kind,
    request_id: requestId ?? null,
    created_at: iso(now),
    parameters: params,
    simulation: {
      duration_seconds: duration,
      wall_duration_ms: wallDuration,
      time_scale: config.time_scale,
      failure_probability: settings.failure_probability,
      seed: config.seed,
      samples: draw,
      outcome,
      starts_at: iso(now + queueMs),
      finishes_at: iso(now + wallDuration),
    },
    stages,
    error: outcome === 'failed' ? { code: spec.failure[0], message: spec.failure[1], stage: stages[activeCount - 1].name } : null,
  };
  if (task.error !== null) {
    const failureStage = stages[activeCount - 1];
    const stageStart = Date.parse(failureStage.starts_at);
    const window = Math.floor((Date.parse(failureStage.ends_at) - stageStart) / 2);
    // Record the diagnosis early in the failing stage, without moving its end.
    if (window > 0) {
      task.runtime_incident = {
        occurred_at: iso(stageStart + Math.floor(draw.incident * window)),
        retryable: spec.failureRetryable === true,
      };
    }
  }
  return { task, timeline: makeTimeline(task) };
}

function makeTimeline(task) {
  const events = [];
  function push(timestamp, level, stage, message) {
    events.push({ seq: events.length + 1, timestamp, level, stage, message });
  }
  push(task.created_at, 'info', 'queue', `Accepted ${task.kind} task ${task.id}; parameters validated; queued for simulation.`);
  push(task.created_at, 'info', 'queue', `Inputs: ${JSON.stringify(task.parameters)}`);
  for (const stage of task.stages) {
    if (stage.outcome === 'skipped') continue;
    push(stage.starts_at, 'info', stage.name, `${stage.description}: started.`);
    if (stage.outcome === 'failed' && task.runtime_incident) {
      push(task.runtime_incident.occurred_at, 'error', stage.name, `Critical runtime incident (${task.error.code}): ${task.error.message}`);
    }
    const midpoint = iso(Math.floor((Date.parse(stage.starts_at) + Date.parse(stage.ends_at)) / 2));
    push(midpoint, 'info', stage.name, `${stage.description}: processing simulated work.`);
    push(stage.ends_at, stage.outcome === 'failed' ? 'error' : 'info', stage.name,
      stage.outcome === 'failed' ? task.error.message : `${stage.description}: completed.`);
  }
  push(task.simulation.finishes_at, task.error ? 'error' : 'info', 'task',
    task.error ? `Task failed with ${task.error.code}.` : 'Task succeeded; simulated result is available.');
  return events;
}

function taskResult(task) {
  const p = task.parameters;
  if (task.kind === 'compile') return { artifact: `sim://artifacts/${task.id}`, repo: p.repo, ref: p.ref, target: p.target };
  if (task.kind === 'deploy') return { deployment: `sim://deployments/${task.id}`, ...p, healthy: true };
  if (task.kind === 'test') return { report: `sim://reports/${task.id}`, ...p, verdict: 'passed' };
  if (task.kind === 'ab') return { report: `sim://experiments/${task.id}`, ...p, verdict: 'passed' };
  return { release: `sim://releases/${task.id}`, ...p, verdict: 'released' };
}

export function projectTask(task, cancellation = null, now = Date.now()) {
  const created = Date.parse(task.created_at);
  const started = Date.parse(task.simulation.starts_at);
  const end = Date.parse(task.simulation.finishes_at);
  const canceledAt = cancellation === null ? null : Date.parse(cancellation.canceled_at);
  const observed = Math.max(created, now);
  const effective = canceledAt ?? Math.min(observed, end);
  const status = cancellation !== null ? 'canceled' : observed >= end ? task.simulation.outcome : observed < started ? 'queued' : 'running';
  const terminal = !['queued', 'running'].includes(status);
  const elapsed = Math.max(0, effective - created);
  const percent = Math.min(100, Math.floor(elapsed / task.simulation.wall_duration_ms * 10000) / 100);
  const stages = task.stages.map(stage => {
    let state = 'pending';
    const startMs = stage.starts_at === null ? null : Date.parse(stage.starts_at);
    const endMs = stage.ends_at === null ? null : Date.parse(stage.ends_at);
    if (startMs !== null && effective >= endMs) state = stage.outcome;
    else if (startMs !== null && effective >= startMs) state = status === 'canceled' ? 'canceled' : 'running';
    else if (terminal) state = 'skipped';
    return {
      name: stage.name,
      description: stage.description,
      status: state,
      started_at: ['pending', 'skipped'].includes(state) ? null : stage.starts_at,
      finished_at: ['succeeded', 'failed'].includes(state) ? stage.ends_at : state === 'canceled' ? cancellation.canceled_at : null,
    };
  });
  const current = status === 'queued' ? 'queue' : stages.find(s => ['running', 'failed', 'canceled'].includes(s.status))?.name ?? (terminal ? null : 'queue');
  return {
    id: task.id,
    kind: task.kind,
    request_id: task.request_id,
    status,
    progress_percent: percent,
    current_stage: current,
    created_at: task.created_at,
    started_at: effective >= started ? task.simulation.starts_at : null,
    finished_at: status === 'canceled' ? cancellation.canceled_at : terminal ? task.simulation.finishes_at : null,
    estimated_finish_at: task.simulation.finishes_at,
    duration_seconds: task.simulation.duration_seconds,
    elapsed_seconds: elapsed / 1000,
    remaining_seconds: terminal ? 0 : Math.max(0, (end - observed) / 1000),
    parameters: task.parameters,
    stages,
    result: status === 'succeeded' ? { simulated: true, ...taskResult(task) } : null,
    error: status === 'failed' ? task.error : null,
    cancellation: cancellation === null ? null : { canceled_at: cancellation.canceled_at, reason: cancellation.reason },
    simulated: true,
  };
}

export function projectMetrics(task, cancellation, now = Date.now()) {
  const observed = projectTask(task, cancellation, now);
  const activeStage = observed.stages.find(stage => stage.status === 'running');
  const cutoff = cancellation === null ? now : Math.min(now, Date.parse(cancellation.canceled_at));
  const incident = task.runtime_incident && Date.parse(task.runtime_incident.occurred_at) <= cutoff
    ? {
        ...task.error,
        occurred_at: task.runtime_incident.occurred_at,
        severity: 'critical',
        requires_stop: observed.status === 'running',
        retryable: task.runtime_incident.retryable,
      }
    : null;
  const latestError = incident === null ? observed.error : task.error;
  return {
    id: observed.id,
    kind: observed.kind,
    status: observed.status,
    observed_at: iso(now),
    current_stage: observed.current_stage,
    estimated_finish_at: observed.estimated_finish_at,
    normal_metrics: {
      progress_percent: observed.progress_percent,
      elapsed_seconds: observed.elapsed_seconds,
      remaining_seconds: observed.remaining_seconds,
      stages_succeeded: observed.stages.filter(stage => stage.status === 'succeeded').length,
      stages_total: observed.stages.length,
      current_stage_elapsed_seconds: activeStage ? (now - Date.parse(activeStage.started_at)) / 1000 : null,
    },
    error_metrics: {
      error_count: latestError === null ? 0 : 1,
      failed_stage_count: observed.stages.filter(stage => stage.status === 'failed').length,
      latest_error: latestError,
      incident,
    },
    simulated: true,
  };
}

export function projectLogs(task, timeline, cancellation, now = Date.now(), { after = 0, limit = 100 } = {}) {
  const end = cancellation === null ? now : Date.parse(cancellation.canceled_at);
  const visible = timeline.filter(event => Date.parse(event.timestamp) <= end);
  if (cancellation !== null) {
    visible.push({ seq: (visible.at(-1)?.seq ?? 0) + 1, timestamp: cancellation.canceled_at, level: 'warn', stage: 'task', message: `Task canceled: ${cancellation.reason}` });
  }
  const remaining = visible.filter(event => event.seq > after);
  const entries = remaining.slice(0, limit);
  return {
    id: task.id,
    kind: task.kind,
    status: projectTask(task, cancellation, now).status,
    entries,
    next_after: entries.at(-1)?.seq ?? after,
    has_more: remaining.length > entries.length,
    total_available: visible.length,
  };
}
