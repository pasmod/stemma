const CANDIDATES = [
  '.',                       // same origin, relative to path mounts like /morphology/
  'http://localhost:47291',
  'http://127.0.0.1:47291',
];

export async function detectApi() {
  for (const base of CANDIDATES) {
    try {
      const r = await Promise.race([
        fetch(`${base}/health`),
        new Promise((_, rej) => setTimeout(() => rej(), 800))
      ]);
      if (r.ok) return base;
    } catch {}
  }
  return null;
}

export async function fetchVerbs(apiBase) {
  const r = await fetch(`${apiBase}/api/verbs`);
  const d = await r.json();
  return d.verbs;
}

export async function fetchCorpusStats(apiBase) {
  const r = await fetch(`${apiBase}/api/corpus/stats`);
  if (!r.ok) throw new Error(`corpus stats failed: ${r.status}`);
  return r.json();
}

export async function fetchStems(apiBase, infinitive) {
  const r = await fetch(`${apiBase}/api/stems/${encodeURIComponent(infinitive)}`);
  const body = await r.json().catch(() => ({}));
  if (!r.ok) {
    const err = new Error(body?.detail?.message || body?.detail || `stems failed: ${r.status}`);
    err.status = r.status;
    err.detail = body?.detail;
    throw err;
  }
  return body;
}

export async function fetchInfinitiveSuggestions(apiBase, q, limit = 20) {
  const u = new URLSearchParams({ q, limit });
  const r = await fetch(`${apiBase}/api/search/infinitives?${u}`);
  if (!r.ok) throw new Error(`infinitive suggest failed: ${r.status}`);
  return r.json();
}

// ── Phase 1: KWIC + rules ──────────────────────────────────────────────

function _qs(params) {
  const u = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v === null || v === undefined || v === '') return;
    u.set(k, v);
  });
  const s = u.toString();
  return s ? `?${s}` : '';
}

export async function suggest(apiBase, kind, q, params = {}) {
  const u = new URLSearchParams({ kind, q, ...params, limit: params.limit ?? 10 });
  const r = await fetch(`${apiBase}/api/search/suggest?${u}`);
  if (!r.ok) throw new Error(`suggest failed: ${r.status}`);
  return r.json();
}

export async function suggestAuthors(apiBase, q, params = {}) {
  const u = new URLSearchParams({ q, ...params, limit: params.limit ?? 20 });
  const r = await fetch(`${apiBase}/api/search/authors?${u}`);
  if (!r.ok) throw new Error(`author suggest failed: ${r.status}`);
  return r.json();
}

export async function searchAffix(apiBase, kind, affix, params = {}) {
  // kind: "suffix" | "prefix"
  const q = _qs(params);
  const r = await fetch(`${apiBase}/api/search/${kind}/${encodeURIComponent(affix)}${q}`);
  if (!r.ok) throw new Error(`search failed: ${r.status}`);
  return r.json();
}

export async function searchAffixStats(apiBase, kind, affix, params = {}) {
  const q = _qs(params);
  const r = await fetch(`${apiBase}/api/search/${kind}/${encodeURIComponent(affix)}/stats${q}`);
  if (!r.ok) throw new Error(`stats failed: ${r.status}`);
  return r.json();
}

export async function wordAttestations(apiBase, word, params = {}) {
  const q = _qs(params);
  const r = await fetch(`${apiBase}/api/word/${encodeURIComponent(word)}/attestations${q}`);
  if (!r.ok) throw new Error(`attestations failed: ${r.status}`);
  return r.json();
}

export async function searchCompounds(apiBase, params = {}) {
  const q = _qs(params);
  const r = await fetch(`${apiBase}/api/compounds/search${q}`);
  if (!r.ok) throw new Error(`compound search failed: ${r.status}`);
  return r.json();
}

export async function generateCompounds(apiBase, payload = {}) {
  const r = await fetch(`${apiBase}/api/compounds/generate`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!r.ok) throw new Error(`compound generation failed: ${r.status}`);
  return r.json();
}

export async function listRules(apiBase, params = {}) {
  const q = _qs(params);
  const r = await fetch(`${apiBase}/api/rules${q}`);
  if (!r.ok) throw new Error(`rules failed: ${r.status}`);
  return r.json();
}

export async function validateAllRules(apiBase) {
  const r = await fetch(`${apiBase}/api/rules/validate-all`, { method: 'POST' });
  if (!r.ok) throw new Error(`validate-all failed: ${r.status}`);
  return r.json();
}

export async function createRule(apiBase, rule) {
  const r = await fetch(`${apiBase}/api/rules`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(rule),
  });
  if (!r.ok) {
    const detail = await r.json().catch(() => ({ detail: r.statusText }));
    throw new Error(detail.detail || `create failed: ${r.status}`);
  }
  return r.json();
}

export async function suggestAffixes(apiBase, q, params = {}) {
  const { kind = 'suffix', ...rest } = params;
  return suggest(apiBase, kind, q, rest);
}

