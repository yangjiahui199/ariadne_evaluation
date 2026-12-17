import { lstat, readdir, readFile } from 'node:fs/promises';
import path from 'node:path';
import { KINDS } from './capabilities.js';
import { TaskStore } from './store.js';

export async function auditProject(context) {
  const report = { valid: true, project_root: context.project_root, task_count: 0, json_files_checked: 0, errors: [], warnings: [] };
  const issue = (file, error) => report.errors.push({ path: file, code: error.code ?? 'DATA_ERROR', message: error.message });
  async function walk(directory, visit, visitDirectory) {
    let info;
    try { info = await lstat(directory); } catch (error) { if (error.code === 'ENOENT') return; issue(directory, error); return; }
    if (!info.isDirectory() || info.isSymbolicLink()) { issue(directory, new Error('Expected a real directory')); return; }
    for (const entry of await readdir(directory, { withFileTypes: true })) {
      const file = path.join(directory, entry.name);
      if (entry.isSymbolicLink()) { issue(file, new Error('Unexpected symlink in simulation data')); continue; }
      if (entry.isDirectory()) {
        try { await visitDirectory?.(file); } catch (error) { issue(file, error); }
        await walk(file, visit, visitDirectory);
      }
      else if (entry.isFile()) {
        try { await visit(file); } catch (error) { issue(file, error); }
      } else issue(file, new Error('Unsupported file type'));
    }
  }
  const taskDirs = new Map();
  await walk(context.data_dir, async file => {
    const relative = path.relative(context.data_dir, file).split(path.sep);
    if (relative[0] === 'tasks') {
      const [, kind, id, name] = relative;
      if (id?.startsWith('.creating-') || name?.endsWith('.tmp')) {
        report.warnings.push({ path: file, message: 'Task publication/cancellation temporary file; check for an active writer before cleanup' });
        return;
      }
      if (relative.length !== 4 || !KINDS.includes(kind) || !new RegExp(`^${kind}_[a-f0-9]{32}$`).test(id) || !['task.json', 'timeline.json', 'cancellation.json'].includes(name)) {
        throw new Error('Unexpected task path; expected tasks/<kind>/<id>/{task,timeline,cancellation}.json');
      }
      taskDirs.set(`${kind}/${id}`, { kind, id });
    }
    if (file.endsWith('.json') || file.endsWith('.lock')) {
      JSON.parse(await readFile(file, 'utf8'));
      report.json_files_checked++;
    } else if (file.endsWith('.jsonl')) {
      for (const line of (await readFile(file, 'utf8')).split('\n').filter(Boolean)) JSON.parse(line);
      report.json_files_checked++;
    }
    if (file.endsWith('.lock')) report.warnings.push({ path: file, message: 'Lock present; verify the recorded process before removing a stale lock' });
  }, file => {
    const relative = path.relative(context.data_dir, file).split(path.sep);
    if (relative[0] !== 'tasks') return;
    if (relative.length === 2 && !KINDS.includes(relative[1])) throw new Error('Unknown task capability directory');
    if (relative.length >= 3 && relative[2].startsWith('.creating-')) return;
    if (relative.length === 3) {
      const [, kind, id] = relative;
      if (!KINDS.includes(kind) || !new RegExp(`^${kind}_[a-f0-9]{32}$`).test(id)) throw new Error('Invalid task directory');
      taskDirs.set(`${kind}/${id}`, { kind, id });
    } else if (relative.length > 3) throw new Error('Unexpected nested directory inside a task');
  });
  const store = new TaskStore(context);
  for (const { kind, id } of taskDirs.values()) {
    try {
      await store.get(kind, id);
      await store.logs(kind, id);
      report.task_count++;
    } catch (error) { issue(path.join(context.data_dir, 'tasks', kind, id), error); }
  }
  report.valid = report.errors.length === 0;
  return report;
}
