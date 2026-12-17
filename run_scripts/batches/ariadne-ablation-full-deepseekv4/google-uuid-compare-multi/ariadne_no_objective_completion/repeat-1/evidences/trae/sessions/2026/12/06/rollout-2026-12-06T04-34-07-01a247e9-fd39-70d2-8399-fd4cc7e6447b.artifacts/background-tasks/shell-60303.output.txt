import { mkdir, readFile, writeFile, readdir, rename, rm, link, unlink } from 'node:fs/promises';
import { randomUUID } from 'node:crypto';
import path from 'node:path';
import { capability, validateParams } from './capabilities.js';
import { makeTask, projectTask, projectMetrics, projectLogs, taskId, validateRequestId, STATUSES } from './engine.js';
import { SimError, invalid, isObject } from './errors.js';
import { validDate, validateTaskRecord, validateTimeline } from './records.js';

function validateId(kind, id) {
  capability(kind);
  if (typeof id !== 'string' || !new RegExp(`^${kind}_[a-f0-9]{32}$`).test(id)) {
    invalid(`Invalid ${kind} task id: expected ${kind}_ followed by 32 hexadecimal characters`);
  }
}

async function readJson(file, { optional = false } = {}) {
  let content;
  try { content = await readFile(file, 'utf8'); } catch (error) {
    if (optional && error.code === 'ENOENT') return undefined;
    if (error.code === 'ENOENT') throw new SimError('NOT_FOUND', `Task data does not exist: ${file}`);
    throw error;
  }
  try { return JSON.parse(content); } catch {
    throw new SimError('DATA_ERROR', `Invalid JSON in task data: ${file}`);
  }
}

const json = value => `${JSON.stringify(value, null, 2)}\n`;

// Publish a complete file exactly once. A hard link is atomic and cannot replace
// an existing cancellation/config, even when several CLI processes race.
export async function publishJsonOnce(file, value) {
  const temporary = `${file}.${randomUUID()}.tmp`;
  await writeFile(temporary, json(value), { flag: 'wx', mode: 0o600 });
  try {
    await link(temporary, file);
    return true;
  } catch (error) {
    if (error.code === 'EEXIST') return false;
    throw error;
  } finally {
    await unlink(temporary).catch(error => { if (error.code !== 'ENOENT') throw error; });
  }
}

export class TaskStore {
  constructor(context, { clock = Date.now } = {}) {
    this.context = context;
    this.clock = clock;
  }

  directory(kind, id) {
    validateId(kind, id);
    return path.join(this.context.data_dir, 'tasks', kind, id);
  }

  async read(kind, id) {
    const dir = this.directory(kind, id);
    const task = await readJson(path.join(dir, 'task.json'));
    validateTaskRecord(task, kind, id, path.join(dir, 'task.json'));
    const savedCancellation = await readJson(path.join(dir, 'cancellation.json'), { optional: true });
    if (savedCancellation !== undefined && (!isObject(savedCancellation) || !validDate(savedCancellation.canceled_at) ||
        typeof savedCancellation.reason !== 'string' || !savedCancellation.reason.trim() ||
        Date.parse(savedCancellation.canceled_at) < Date.parse(task.created_at) ||
        Date.parse(savedCancellation.canceled_at) >= Date.parse(task.simulation.finishes_at))) {
      throw new SimError('DATA_ERROR', `Invalid cancellation record: ${dir}/cancellation.json`);
    }
    return { task, cancellation: savedCancellation ?? null, dir };
  }

  async create(kind, parameters, requestId) {
    const params = validateParams(kind, parameters);
    validateRequestId(requestId);
    const id = taskId(kind, requestId);
    const dir = this.directory(kind, id);
    const existing = async () => {
      const record = await this.read(kind, id);
      if (record.task.request_id !== requestId || JSON.stringify(record.task.parameters) !== JSON.stringify(params)) {
        throw new SimError('CONFLICT', `Request id '${requestId}' was already used with different parameters`);
      }
      return { ...projectTask(record.task, record.cancellation, this.clock()), reused: true };
    };
    if (requestId !== undefined) {
      try { return await existing(); } catch (error) { if (error.code !== 'NOT_FOUND') throw error; }
    }
    const parent = path.dirname(dir);
    await mkdir(parent, { recursive: true, mode: 0o700 });
    const staging = path.join(parent, `.creating-${randomUUID()}`);
    await mkdir(staging, { mode: 0o700 });
    try {
      const now = this.clock();
      const { task, timeline } = makeTask({ kind, parameters: params, config: this.context.config, requestId, id, now });
      await writeFile(path.join(staging, 'task.json'), json(task), { flag: 'wx', mode: 0o600 });
      await writeFile(path.join(staging, 'timeline.json'), json(timeline), { flag: 'wx', mode: 0o600 });
      try { await rename(staging, dir); } catch (error) {
        if (requestId !== undefined && ['EEXIST', 'ENOTEMPTY'].includes(error.code)) return await existing();
        throw error;
      }
      return { ...projectTask(task, null, now), reused: false };
    } finally {
      await rm(staging, { recursive: true, force: true });
    }
  }

  async get(kind, id) {
    const { task, cancellation } = await this.read(kind, id);
    return projectTask(task, cancellation, this.clock());
  }

  async metrics(kind, id) {
    const { task, cancellation } = await this.read(kind, id);
    return projectMetrics(task, cancellation, this.clock());
  }

  async logs(kind, id, options) {
    const { task, cancellation, dir } = await this.read(kind, id);
    const timeline = await readJson(path.join(dir, 'timeline.json'));
    validateTimeline(timeline, task, path.join(dir, 'timeline.json'));
    return projectLogs(task, timeline, cancellation, this.clock(), options);
  }

  async cancel(kind, id, reason = 'Canceled by caller') {
    if (typeof reason !== 'string' || !reason.trim() || reason.length > 2048 || /[\u0000-\u001f\u007f]/u.test(reason)) invalid('--reason must be nonempty text without control characters (max 2048 characters)');
    const record = await this.read(kind, id);
    const now = Math.max(this.clock(), Date.parse(record.task.created_at));
    const snapshot = projectTask(record.task, record.cancellation, now);
    if (!['queued', 'running'].includes(snapshot.status)) return { ...snapshot, changed: false };
    const changed = await publishJsonOnce(path.join(record.dir, 'cancellation.json'), { canceled_at: new Date(now).toISOString(), reason: reason.trim() });
    return { ...await this.get(kind, id), changed };
  }

  async list(kind, { status, offset = 0, limit = 100 } = {}) {
    capability(kind);
    if (status !== undefined && !STATUSES.includes(status)) invalid(`--status must be one of ${STATUSES.join(', ')}`);
    const parent = path.join(this.context.data_dir, 'tasks', kind);
    let entries;
    try { entries = await readdir(parent, { withFileTypes: true }); } catch (error) {
      if (error.code === 'ENOENT') return { kind, tasks: [], total: 0, offset, limit, has_more: false };
      throw error;
    }
    const now = this.clock();
    const tasks = [];
    for (const entry of entries) {
      if (!entry.isDirectory() || entry.name.startsWith('.')) continue;
      const record = await this.read(kind, entry.name);
      const task = projectTask(record.task, record.cancellation, now);
      if (status === undefined || task.status === status) tasks.push(task);
    }
    tasks.sort((a, b) => b.created_at.localeCompare(a.created_at) || a.id.localeCompare(b.id));
    return { kind, tasks: tasks.slice(offset, offset + limit), total: tasks.length, offset, limit, has_more: offset + limit < tasks.length };
  }
}
