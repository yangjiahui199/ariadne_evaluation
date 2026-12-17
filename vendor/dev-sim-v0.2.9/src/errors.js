export class SimError extends Error {
  constructor(code, message, details) {
    super(message);
    this.name = 'SimError';
    this.code = code;
    this.details = details;
  }
}

export function invalid(message, details) {
  throw new SimError('VALIDATION_ERROR', message, details);
}

export function isObject(value) {
  return value !== null && typeof value === 'object' && !Array.isArray(value);
}

export function checkKeys(object, allowed, path) {
  if (!isObject(object)) invalid(`${path} must be an object`);
  for (const key of Object.keys(object)) {
    if (!allowed.includes(key)) invalid(`Unknown field ${path}.${key}`);
  }
}
