import { checkKeys, invalid } from './errors.js';

// These operations do not impose dependencies on one another. References are
// opaque strings, so the caller can supply artifacts from any external system.
export const CAPABILITIES = {
  compile: {
    description: 'Compile code and produce a simulated artifact',
    duration: [1800, 3000],
    required: ['repo', 'ref'],
    optional: { target: 'default' },
    stages: [
      ['checkout', 'Resolve and check out source revision'],
      ['dependencies', 'Resolve build dependencies'],
      ['compile', 'Compile source and link targets'],
      ['package', 'Package and register build artifact'],
    ],
    failure: ['BUILD_FAILED', 'Simulated compiler error: unresolved symbol in the build target.'],
    failureStage: 2,
  },
  deploy: {
    description: 'Deploy an artifact into an environment',
    duration: [1200, 2400],
    required: ['service', 'artifact', 'env'],
    optional: {},
    stages: [
      ['validate', 'Validate artifact and environment'],
      ['provision', 'Prepare environment resources'],
      ['rollout', 'Roll out service instances'],
      ['healthcheck', 'Check service readiness'],
    ],
    failure: ['DEPLOY_FAILED', 'Simulated readiness probe failure: instances did not become healthy.'],
    failureStage: 3,
    failureRetryable: true,
  },
  test: {
    description: 'Run a functional test suite against an environment',
    duration: [1800, 3000],
    required: ['suite', 'env'],
    optional: { service: null },
    stages: [
      ['prepare', 'Prepare fixtures and test environment'],
      ['execute', 'Execute functional test cases'],
      ['assertions', 'Validate responses and assertions'],
      ['report', 'Publish functional test report'],
    ],
    failure: ['FUNCTIONAL_TEST_FAILED', 'Simulated assertion failure: expected a successful response, received an error.'],
    failureStage: 2,
  },
  ab: {
    description: 'Compare baseline and candidate in an AB experiment',
    duration: [7200, 14400],
    required: ['baseline', 'candidate', 'metric', 'env'],
    optional: { traffic_percent: 10 },
    stages: [
      ['validate', 'Validate experiment variants and traffic allocation'],
      ['warmup', 'Warm up baseline and candidate traffic'],
      ['observe', 'Collect simulated experiment observations'],
      ['analyze', 'Analyze metric and guardrail results'],
    ],
    failure: ['AB_VALIDATION_FAILED', 'Simulated experiment guardrail failure: the candidate regressed.'],
    failureStage: 3,
  },
  cd: {
    description: 'Release an artifact and observe the rollout',
    duration: [36000, 54000],
    required: ['service', 'artifact', 'env'],
    optional: { strategy: 'canary' },
    stages: [
      ['preflight', 'Check release inputs and rollout policy'],
      ['canary', 'Release the first traffic cohort'],
      ['promote', 'Progressively promote the release'],
      ['observe', 'Observe the release health window'],
    ],
    failure: ['RELEASE_FAILED', 'Simulated release guardrail failure: rollout stopped for operator action.'],
    failureStage: 3,
  },
};

export const KINDS = Object.keys(CAPABILITIES);

export function capability(kind) {
  if (!Object.hasOwn(CAPABILITIES, kind)) invalid(`Unknown capability '${kind}'; use ${KINDS.join(', ')}`);
  return CAPABILITIES[kind];
}

export function validateParams(kind, input) {
  const spec = capability(kind);
  checkKeys(input, [...spec.required, ...Object.keys(spec.optional)], `${kind}.parameters`);
  const params = {};
  for (const name of [...spec.required, ...Object.keys(spec.optional)]) {
    const value = input[name] ?? spec.optional[name];
    if (name === 'traffic_percent') {
      if (typeof value !== 'number' || !Number.isFinite(value) || value <= 0 || value > 100) {
        invalid('--traffic-percent must be a number greater than 0 and at most 100');
      }
      params[name] = value;
      continue;
    }
    if (value === null && !spec.required.includes(name)) continue;
    if (typeof value !== 'string' || !value.trim() || value.length > 2048 || /[\u0000-\u001f\u007f]/u.test(value)) {
      invalid(`--${name.replaceAll('_', '-')} is required and must be a nonempty string without control characters (max 2048 characters)`);
    }
    params[name] = value.trim();
  }
  if (kind === 'ab' && params.baseline === params.candidate) invalid('AB baseline and candidate must be different');
  if (kind === 'cd' && !['canary', 'rolling', 'blue-green'].includes(params.strategy)) {
    invalid('--strategy must be canary, rolling, or blue-green');
  }
  return params;
}
