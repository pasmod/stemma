import { useEffect, useState } from 'react';
import { listRules, createRule, validateAllRules } from '../api.js';

const CONFIDENCE_LABELS = {
  confirmed:      'تأیید شده',
  needs_evidence: 'نیازمند شواهد',
  hypothesis:     'فرضیه',
};

const TYPE_LABELS = {
  suffix: 'پسوند',
  prefix: 'پیشوند',
  infix:  'میانوند',
};

const fa = n => Number(n).toLocaleString('fa-IR');

// Strip the noun phrase "بن یک" / "بن دو" / "مصدر" / "ماده بن دو" around the
// bracketed operation so we can show just the morphological op compactly.
//   "بن یک[−خت، خ→ز] → بن دو"   →  "−خت، خ→ز"
//   "مصدر[−ن] → بن یک"          →  "−ن"
//   "ماده بن دو[K-a/-ā] → +h"   →  "K-a/-ā → +h"
function extractOp(pattern) {
  if (!pattern) return null;
  const i = pattern.indexOf('[');
  if (i < 0) return pattern;
  return pattern
    .slice(i)
    .replace(/^\[/, '')
    .replace(/\]/, '')
    .replace(/\s*→\s*(بن یک|بن دو|مصدر|ماده بن دو)\s*$/, '')
    .trim();
}

export default function RulesPanel({ apiReady, apiBase, onSearchMorpheme, highlightRuleId, onHighlightDone }) {
  const [rules,         setRules]         = useState([]);
  const [loading,       setLoading]       = useState(false);
  const [error,         setError]         = useState(null);
  const [filter,        setFilter]        = useState({ confidence: '', morpheme_type: '' });
  const [showAdd,       setShowAdd]       = useState(false);
  const [revalidating,  setRevalidating]  = useState(false);
  const [revalidateMsg, setRevalidateMsg] = useState(null);

  // When a rule ID is pushed (via /rules?highlight=…), scroll to and flash
  // the target rule card.  We wait a tick so that any closed section has time
  // to auto-open (forceOpen prop) and render the card into the DOM before we
  // try to find it.
  useEffect(() => {
    if (!highlightRuleId) return;
    let cancelled = false;
    const tryFlash = (attemptsLeft) => {
      if (cancelled) return;
      const el = document.getElementById(`rule-row-${highlightRuleId}`);
      if (el) {
        el.scrollIntoView({ behavior: 'smooth', block: 'center' });
        el.classList.add('rule-row--highlight');
        setTimeout(() => {
          el.classList.remove('rule-row--highlight');
          onHighlightDone?.();
        }, 2400);
      } else if (attemptsLeft > 0) {
        setTimeout(() => tryFlash(attemptsLeft - 1), 120);
      } else {
        onHighlightDone?.();
      }
    };
    tryFlash(10);
    return () => { cancelled = true; };
  }, [highlightRuleId, rules]);

  async function load() {
    if (!apiReady) return;
    setLoading(true);
    setError(null);
    try {
      const params = {};
      if (filter.confidence)    params.confidence    = filter.confidence;
      if (filter.morpheme_type) params.morpheme_type = filter.morpheme_type;
      const r = await listRules(apiBase, params);
      setRules(r.rules || []);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { load(); }, [apiReady, apiBase, filter.confidence, filter.morpheme_type]);

  return (
    <div className="rules-panel">
      <div className="rules-toolbar" dir="rtl">
        <select
          value={filter.confidence}
          onChange={e => setFilter({ ...filter, confidence: e.target.value })}
        >
          <option value="">همه سطوح اعتبار</option>
          <option value="confirmed">تأیید شده</option>
          <option value="needs_evidence">نیازمند شواهد</option>
          <option value="hypothesis">فرضیه</option>
        </select>
        <select
          value={filter.morpheme_type}
          onChange={e => setFilter({ ...filter, morpheme_type: e.target.value })}
        >
          <option value="">همه انواع</option>
          <option value="suffix">پسوند</option>
          <option value="prefix">پیشوند</option>
          <option value="infix">میانوند</option>
        </select>
        <span className="rules-count">{fa(rules.length)} قاعده</span>
        <button
          className="revalidate-all-btn"
          onClick={async () => {
            setRevalidating(true);
            setRevalidateMsg(null);
            try {
              const r = await validateAllRules(apiBase);
              setRevalidateMsg(`بازنگری شد: ${fa(r.updated)} از ${fa(r.total)} قاعده`);
              load();
            } catch (e) {
              setRevalidateMsg(`خطا: ${e.message}`);
            } finally {
              setRevalidating(false);
            }
          }}
          disabled={!apiReady || revalidating}
          title="اعتبارسنجی همه دستورها در برابر پیکره"
        >
          {revalidating ? '…' : '↻ بازنگری همه'}
        </button>
        <button className="add-rule-btn" onClick={() => setShowAdd(s => !s)}>
          {showAdd ? 'بستن' : '+ افزودن دستور'}
        </button>
      </div>

      {revalidateMsg && <div className="revalidate-msg" dir="rtl">{revalidateMsg}</div>}

      {showAdd && (
        <AddRuleForm
          apiBase={apiBase}
          onCreated={() => { setShowAdd(false); load(); }}
        />
      )}

      {!apiReady && <div className="search-empty">API در دسترس نیست.</div>}
      {error && <div className="search-error">خطا: {error}</div>}
      {loading && <div className="search-empty">در حال بارگذاری…</div>}

      {rules.length > 0 && (
        <RulesGrouped
          rules={rules}
          highlightRuleId={highlightRuleId}
        />
      )}
    </div>
  );
}

const CATEGORY_SECTIONS = [
  { key: 'kazem-stem',        title: 'دستورهای کاظم — استخراج بن', subtitle: 'تأیید شده توسط کاظم' },
  { key: 'sample-derivation', title: 'نمونه‌های مشتق‌سازی',       subtitle: 'بدون تأیید کاظم — فقط برای آزمایش سیستم' },
];

function RulesGrouped({ rules, highlightRuleId }) {
  const buckets = { 'kazem-stem': [], 'sample-derivation': [], 'other': [] };
  for (const r of rules) {
    const cat = r.category || 'other';
    if (buckets[cat]) buckets[cat].push(r);
    else buckets['other'].push(r);
  }
  const otherSection = buckets.other.length > 0
    ? [{ key: 'other', title: 'سایر قواعد', subtitle: '', items: buckets.other }]
    : [];
  const sections = [
    ...CATEGORY_SECTIONS.map(s => ({ ...s, items: buckets[s.key] })),
    ...otherSection,
  ].filter(s => s.items.length > 0);

  return (
    <div className="rules-sections">
      {sections.map(s => (
        <RulesSection
          key={s.key}
          title={s.title}
          subtitle={s.subtitle}
          rules={s.items}
          forceOpen={!!highlightRuleId && s.items.some(r => r.rule_id === highlightRuleId)}
        />
      ))}
    </div>
  );
}

function RulesSection({ title, subtitle, rules, forceOpen }) {
  const [open, setOpen] = useState(!!forceOpen);
  useEffect(() => { if (forceOpen) setOpen(true); }, [forceOpen]);
  return (
    <section className="rules-section" dir="rtl">
      <header className="rules-section__head" onClick={() => setOpen(o => !o)}>
        <span className="rules-section__chevron" aria-hidden="true">{open ? '▾' : '▸'}</span>
        <div className="rules-section__titles">
          <h2 className="rules-section__title">{title}</h2>
          {subtitle && <p className="rules-section__sub">{subtitle}</p>}
        </div>
        <span className="rules-section__count">{fa(rules.length)}</span>
      </header>
      {open && (
        <div className="rules-list">
          {rules.map(r => {
            return (
            <article
              key={r.rule_id}
              id={`rule-row-${r.rule_id}`}
              className="rule-card"
              dir="rtl"
            >
              <header className="rule-head">
                <span className="rule-morph">{r.morpheme}</span>
                <span className={`rule-type rule-type--${r.morpheme_type}`}>
                  {TYPE_LABELS[r.morpheme_type] || r.morpheme_type}
                </span>
                <span className={`rule-conf rule-conf--${r.confidence}`}>
                  {CONFIDENCE_LABELS[r.confidence] || r.confidence}
                </span>
              </header>
              <div className="rule-body">
                {(extractOp(r.pattern) || r.latin_pattern) && (
                  <div className="rule-ops">
                    {extractOp(r.pattern) && (
                      <span className="rule-op rule-op--fa">{extractOp(r.pattern)}</span>
                    )}
                    {r.latin_pattern && (
                      <span className="rule-op rule-op--latin" dir="ltr">{r.latin_pattern}</span>
                    )}
                  </div>
                )}
                <div className="rule-meaning">{r.meaning}</div>
                {r.latin_meaning && (
                  <div className="rule-meaning rule-meaning--latin" dir="ltr">{r.latin_meaning}</div>
                )}
                {r.examples?.curated?.length > 0 && (
                  <div className="rule-curated">
                    <span className="rule-curated-label">نمونه‌ها:</span>
                    {r.examples.curated.map((ex, i) => (
                      <span key={i} className="rule-curated-item">
                        <span className="rule-curated-word">{ex.word}</span>
                        <span className="rule-curated-gloss">{ex.gloss.split('/')[1]?.trim() || ex.gloss}</span>
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </article>
            );
          })}
        </div>
      )}
    </section>
  );
}

function AddRuleForm({ apiBase, onCreated }) {
  const [form, setForm] = useState({
    rule_id: '', pattern: '', morpheme: '',
    morpheme_type: 'suffix', meaning: '', confidence: 'needs_evidence',
  });
  const [busy, setBusy] = useState(false);
  const [err, setErr]   = useState(null);

  function set(k, v) { setForm(f => ({ ...f, [k]: v })); }

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setErr(null);
    try {
      await createRule(apiBase, form);
      onCreated();
    } catch (e) {
      setErr(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="add-rule" onSubmit={submit} dir="rtl">
      <div className="add-row">
        <input placeholder="شناسه (یکتا)" required value={form.rule_id} onChange={e => set('rule_id', e.target.value)} />
        <input placeholder="تکواژ، مثل نا" required value={form.morpheme} onChange={e => set('morpheme', e.target.value)} />
        <select value={form.morpheme_type} onChange={e => set('morpheme_type', e.target.value)}>
          <option value="suffix">پسوند</option>
          <option value="prefix">پیشوند</option>
          <option value="infix">میانوند</option>
        </select>
      </div>
      <div className="add-row">
        <input placeholder="الگو، مثل صفت + نا = اسم" required value={form.pattern} onChange={e => set('pattern', e.target.value)} />
        <input placeholder="معنی / نقش" required value={form.meaning} onChange={e => set('meaning', e.target.value)} />
        <select value={form.confidence} onChange={e => set('confidence', e.target.value)}>
          <option value="needs_evidence">نیازمند شواهد</option>
          <option value="hypothesis">فرضیه</option>
          <option value="confirmed">تأیید شده</option>
        </select>
      </div>
      {err && <div className="search-error">{err}</div>}
      <button type="submit" disabled={busy}>
        {busy ? 'در حال افزودن…' : 'افزودن و اعتبارسنجی'}
      </button>
    </form>
  );
}
