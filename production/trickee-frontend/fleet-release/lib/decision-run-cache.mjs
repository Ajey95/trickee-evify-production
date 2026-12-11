function canonicalRequestValue(value) {
  if (Array.isArray(value)) return value.map((item) => canonicalRequestValue(item));
  if (value && typeof value === "object") {
    return Object.keys(value)
      .sort()
      .reduce((result, key) => {
        const item = value[key];
        if (item !== undefined && typeof item !== "function" && typeof item !== "symbol") {
          result[key] = canonicalRequestValue(item);
        }
        return result;
      }, {});
  }
  return value;
}

function requestKey(stepId, payload) {
  return JSON.stringify([stepId, canonicalRequestValue(payload)]);
}

function failedResult(error) {
  return {
    success: false,
    data: null,
    error: error instanceof Error ? error.message : "Decision request failed.",
  };
}

export function createDecisionRunCache() {
  return new DecisionRunCache();
}

class DecisionRunCache extends Map {
  generation = 0;
  deadlines = new Map();
  clear() {
    super.clear();
    this.deadlines.clear();
    this.generation++;
  }
  delete(key) { this.deadlines.delete(key); return super.delete(key); }
}
const monotonic = () => typeof performance === 'object' && typeof performance.now === 'function' ? performance.now() : NaN;
function decisionWindow(result, startedWall, startedMono) {
  const states = [];
  let positive = false, visited = 0;
  function walk(value, depth = 0) {
    if (!value || typeof value !== 'object' || depth > 8 || visited++ > 256) return;
    if (Array.isArray(value)) { value.slice(0, 100).forEach(item => walk(item, depth + 1)); return; }
    if (value.decision_authorized === true) positive = true;
    if (typeof value.mode === 'string' && 'can_authorize' in value) { states.push(value); return; }
    Object.values(value).forEach(item => walk(item, depth + 1));
  }
  walk(result?.data);
  if (!states.length) return positive ? { invalid: true } : { informational: true };
  const eligible = states.every(state => state.policy_version === 'ev-supervisor-v1' &&
    ((state.mode === 'verified' && state.source === 'v4.1' && state.can_authorize === true && state.confidence === 'engineering_reserve') ||
     (state.mode === 'estimated' && state.source === 'gps_vehicle_baseline' && state.can_authorize === false && state.confidence === 'heuristic_unvalidated')) &&
    Number.isFinite(state.range_lower_km) && state.range_lower_km >= 0 &&
    Number.isFinite(state.estimated_soc_pct) && state.estimated_soc_pct >= 0 && state.estimated_soc_pct <= 100);
  if (!eligible) return { invalid: positive, uncached: true };
  const expiry = Math.min(...states.map(state => Date.parse(state.expires_at)));
  const lifetime = Math.min(...states.map(state => Date.parse(state.expires_at) - Date.parse(state.evaluated_at)));
  const wall = Date.now(), mono = monotonic(), elapsed = mono - startedMono;
  const remaining = Math.min(expiry - wall, lifetime - elapsed);
  if (!Number.isFinite(remaining) || remaining <= 0 || elapsed < 0 || wall < startedWall) return { invalid: positive, uncached: true };
  return { wall, expiresWall: wall + remaining, expiresMono: mono + remaining };
}

export async function runCachedDecisionSteps(cache, steps) {
  const generation = cache.generation;
  const entries = await Promise.all(steps.map(async (step) => {
    const key = requestKey(step.id, step.payload);
    const cachedResult = cache.get(key);
    const deadline = cache.deadlines?.get(key);
    if (cachedResult && (!deadline || (Date.now() >= deadline.wall && Date.now() < deadline.expiresWall && monotonic() < deadline.expiresMono)))
      return [step.id, { result: cachedResult, cached: true }];
    if (cachedResult) cache.delete(key);

    let result;
    const startedWall = Date.now(), startedMono = monotonic();
    try {
      result = await step.run();
    } catch (error) {
      result = failedResult(error);
    }
    if (generation !== cache.generation) return [step.id, { result: failedResult(new Error('Decision context changed. Run a fresh request.')), cached: false }];
    if (result?.success) {
      const window = decisionWindow(result, startedWall, startedMono);
      if (window.invalid) result = failedResult(new Error('Current decision evidence is unavailable or expired.'));
      else if (!window.uncached) {
        cache.set(key, result);
        if (!window.informational) cache.deadlines?.set(key, window);
      }
    }
    return [step.id, { result, cached: false }];
  }));

  return Object.fromEntries(entries);
}
