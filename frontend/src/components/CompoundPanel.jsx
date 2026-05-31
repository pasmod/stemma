import { useState } from 'react';
import { generateCompounds, searchCompounds } from '../api.js';

const LAYERS = [
  { value: '',                  label: 'همه لایه‌ها' },
  { value: 'classical_poetry',  label: 'شعر کلاسیک' },
  { value: 'classical_prose',   label: 'نثر کلاسیک' },
  { value: 'modern_standard',   label: 'فارسی معیار' },
  { value: 'modern_news',       label: 'خبری' },
];

const fa = n => Number(n || 0).toLocaleString('fa-IR');
const RULE_OPTIONS = [
  { id: 'fused', label: 'پیوسته' },
  { id: 'zwnj',  label: 'نیم‌فاصله' },
  { id: 'hyphen', label: 'خط تیره' },
];
const CONSTRUCTIONS = [
  { id: 'nn', label: 'اسم + اسم', left: 'اسم', right: 'اسم' },
  { id: 'prefix_n', label: 'پیشوند + اسم', left: 'پیشوند', right: 'اسم' },
  { id: 'prefix_adj', label: 'پیشوند + صفت', left: 'پیشوند', right: 'صفت' },
  { id: 'adj_n', label: 'صفت + اسم', left: 'صفت', right: 'اسم' },
  { id: 'n_adj', label: 'اسم + صفت', left: 'اسم', right: 'صفت' },
  { id: 'n_present', label: 'اسم + بن دو', left: 'اسم', right: 'بن دو' },
  { id: 'present_n', label: 'بن دو + اسم', left: 'بن دو', right: 'اسم' },
];

export default function CompoundPanel({ apiReady, apiBase, onOpenCorpusWord }) {
  const [noun,       setNoun]       = useState('');
  const [right,      setRight]      = useState('');
  const [construction, setConstruction] = useState('nn');
  const [activeRules, setActiveRules] = useState(['fused', 'zwnj', 'hyphen']);
  const [layer,      setLayer]      = useState('');
  const [centuryMin, setCenturyMin] = useState('');
  const [centuryMax, setCenturyMax] = useState('');
  const [data,       setData]       = useState(null);
  const [loading,    setLoading]    = useState(false);
  const [error,      setError]      = useState(null);

  async function run(e) {
    e?.preventDefault();
    const left = noun.trim();
    const second = right.trim();
    if (!apiReady || (!left && !second)) return;
    setLoading(true);
    setError(null);
    try {
      const common = {
        layer: layer || undefined,
        century_min: centuryMin || undefined,
        century_max: centuryMax || undefined,
      };
      const rules = activeRules.length ? activeRules : RULE_OPTIONS.map(r => r.id);
      const result = left && second
        ? await generateCompounds(apiBase, { left, right: second, construction, rules, ...common })
        : await searchCompounds(apiBase, {
            noun: left || second,
            position: left ? 'left' : 'right',
            construction,
            rules: rules.join(','),
            limit: 36,
            ...common,
          });
      setData(result);
    } catch (err) {
      setError(err.message);
      setData(null);
    } finally {
      setLoading(false);
    }
  }

  function toggleRule(ruleId) {
    setActiveRules(prev => (
      prev.includes(ruleId)
        ? prev.filter(id => id !== ruleId)
        : [...prev, ruleId]
    ));
  }

  return (
    <div className="compound-panel">
      <form className="search-form compound-form" onSubmit={run}>
        <div className="compound-builder" dir="rtl">
          <div className="compound-field">
            <span className="compound-label">الگو</span>
            <select
              className="search-select compound-select"
              value={construction}
              onChange={e => setConstruction(e.target.value)}
            >
              {CONSTRUCTIONS.map(c => (
                <option key={c.id} value={c.id}>{c.label}</option>
              ))}
            </select>
          </div>

          <div className="compound-rule-toggles" aria-label="شیوه نوشتار">
            {RULE_OPTIONS.map(rule => (
              <button
                key={rule.id}
                type="button"
                className={`compound-toggle${activeRules.includes(rule.id) ? ' active' : ''}`}
                onClick={() => toggleRule(rule.id)}
              >
                {rule.label}
              </button>
            ))}
          </div>
        </div>

        <div className="compound-input-grid">
          <div className="compound-slot">
            <span className="compound-label">جایگاه اول · {CONSTRUCTIONS.find(c => c.id === construction)?.left || 'N'}</span>
            <input
              className="search-input compound-input"
              type="text"
              placeholder="مثل کتاب"
              value={noun}
              onChange={e => setNoun(e.target.value)}
              dir="rtl"
              autoComplete="off"
            />
          </div>
          <span className="compound-plus">+</span>
          <div className="compound-slot">
            <span className="compound-label">جایگاه دوم · {CONSTRUCTIONS.find(c => c.id === construction)?.right || 'N'}</span>
            <input
              className="search-input compound-input"
              type="text"
              placeholder="مثل خانه"
              value={right}
              onChange={e => setRight(e.target.value)}
              dir="rtl"
              autoComplete="off"
            />
          </div>
          <button
            className="search-submit"
            type="submit"
            disabled={!apiReady || (!noun.trim() && !right.trim()) || activeRules.length === 0 || loading}
          >
            {loading ? '…' : noun.trim() && right.trim() ? 'ساختن' : 'یافتن'}
          </button>
        </div>

        <div className="search-row search-filters">
          <select
            className="search-select"
            value={layer}
            onChange={e => setLayer(e.target.value)}
            aria-label="لایه پیکره"
          >
            {LAYERS.map(l => (
              <option key={l.value} value={l.value}>{l.label}</option>
            ))}
          </select>

          <input
            className="search-num"
            type="number"
            min="1"
            max="21"
            placeholder="قرن از"
            value={centuryMin}
            onChange={e => setCenturyMin(e.target.value)}
          />
          <input
            className="search-num"
            type="number"
            min="1"
            max="21"
            placeholder="تا"
            value={centuryMax}
            onChange={e => setCenturyMax(e.target.value)}
          />
        </div>
      </form>

      {!apiReady && (
        <div className="search-empty">برای جستجوی ترکیب‌ها ابتدا باید API بالا باشد.</div>
      )}
      {error && <div className="search-error">خطا: {error}</div>}

      {!loading && !data && apiReady && (
        <div className="empty-state">
          <p>یک جایگاه را پر کنید تا همان جایگاه در پیکره جستجو شود؛ یا هر دو جایگاه را پر کنید تا صورت‌های ممکن ساخته و سنجیده شوند.</p>
        </div>
      )}

      {data && (
        <>
          <div className="search-summary" dir="rtl">
            <span className="summary-total">{fa(data.total)} ترکیب</span>
            {data.query?.anchor ? (
              <span className="agg-chip agg-chip--layer">یافت‌شده با قاعده در پیکره</span>
            ) : (
              <>
                <span className="agg-chip agg-chip--layer">ساخته‌شده با قاعده</span>
                <span className="agg-chip agg-chip--century">{fa(data.attested)} دارای شاهد</span>
              </>
            )}
          </div>

          <div className="compound-grid">
            {(data.items || []).map(item => (
              <CompoundCard
                key={item.form}
                item={item}
                noun={data.query?.left || data.query?.anchor}
                onOpenCorpusWord={onOpenCorpusWord}
              />
            ))}
          </div>

          {(!data.items || data.items.length === 0) && (
            <div className="search-empty">ترکیب همخوانی یافت نشد.</div>
          )}
        </>
      )}
    </div>
  );
}

function CompoundCard({ item, noun, onOpenCorpusWord }) {
  const canOpenCorpus = item.attested && item.count > 0;
  return (
    <div className={`compound-card compound-card--${item.source || 'corpus'}`} dir="rtl">
      <button
        className={`compound-form-word${canOpenCorpus ? '' : ' compound-form-word--plain'}`}
        type="button"
        onClick={canOpenCorpus ? () => onOpenCorpusWord?.(item.form) : undefined}
        title={canOpenCorpus ? 'نمایش نمونه‌ها در پیکره' : undefined}
        disabled={!canOpenCorpus}
      >
        <HighlightedForm form={item.form} noun={noun} />
      </button>

      <div className="badges">
        <span className={`badge ${item.attested ? 'badge-status-attested' : 'badge-status-potential'}`}>
          {sourceLabel(item)}
        </span>
        <span className={`badge compound-confidence compound-confidence--${item.confidence || 'needs_review'}`}>
          {confidenceLabel(item.confidence)}
        </span>
        <span className="badge badge-cat-nominal">ترکیب واژگانی</span>
      </div>

      <div className="compound-pattern">{item.pattern}</div>
      {item.description && <div className="card-desc">{item.description}</div>}

      {item.parts?.length > 1 && (
        <div className="card-segs compound-segs">
          {item.parts.map((part, i) => (
            <span key={`${part}-${i}`}>
              {i > 0 && <span className="compound-seg-plus">+</span>}
              <span className={`seg ${part === noun ? 'seg-stem' : 'seg-affix'}`}>{part}</span>
            </span>
          ))}
        </div>
      )}

      <div className="compound-count">
        {item.attested ? `${fa(item.count)} شاهد در پیکره` : 'هنوز شاهدی در پیکره یافت نشد'}
      </div>
    </div>
  );
}

function sourceLabel(item) {
  if (item.source === 'rule_corpus') return 'قاعده + پیکره';
  if (item.source === 'rule') return 'قاعده';
  return 'پیکره';
}

function confidenceLabel(confidence) {
  if (confidence === 'confirmed') return 'تاییدشده';
  return 'نیازمند بازبینی';
}

function HighlightedForm({ form, noun }) {
  if (!noun || !form.includes(noun)) return <span>{form}</span>;
  const [before, after] = form.split(noun, 2);
  return (
    <>
      {before && <span>{before}</span>}
      <mark>{noun}</mark>
      {after && <span>{after}</span>}
    </>
  );
}
