import { useEffect, useRef, useState } from 'react';
import { searchAffix, wordAttestations, suggest, suggestAuthors } from '../api.js';
import KwicRow from './KwicRow.jsx';
import CompoundPanel from './CompoundPanel.jsx';

const LAYERS = [
  { value: '',                  label: 'همه لایه‌ها' },
  { value: 'classical_poetry',  label: 'شعر کلاسیک' },
  { value: 'classical_prose',   label: 'نثر کلاسیک' },
  { value: 'modern_standard',   label: 'فارسی معیار' },
  { value: 'modern_news',       label: 'خبری' },
];

const MODES = [
  { value: 'suffix', label: 'پسوند' },
  { value: 'prefix', label: 'پیشوند' },
  { value: 'word',   label: 'واژه' },
];

const SEARCH_KINDS = [
  { value: 'attestation', label: 'واژه / وند' },
  { value: 'compound',    label: 'ترکیب' },
];

const CONFIDENCE_LABEL = {
  confirmed:      'تأییدشده',
  needs_evidence: 'نیازمند شواهد',
  hypothesis:     'فرضیه',
};

const fa = n => Number(n).toLocaleString('fa-IR');
const SUGGESTION_LIMIT = 20;

export default function SearchPanel({ apiReady, apiBase, initialQuery, initialMode, initialStemType, onOpenCorpusWord }) {
  const [searchKind, setSearchKind] = useState(initialMode === 'compound' ? 'compound' : 'attestation');
  const [mode,        setMode]        = useState(MODES.some(m => m.value === initialMode) ? initialMode : 'suffix');
  const [query,       setQuery]       = useState(initialQuery || '');
  const [layer,       setLayer]       = useState('');
  const [centuryMin,  setCenturyMin]  = useState('');
  const [centuryMax,  setCenturyMax]  = useState('');
  const [poet,        setPoet]        = useState('');
  const [page,        setPage]        = useState(1);
  const [data,        setData]        = useState(null);
  const [loading,     setLoading]     = useState(false);
  const [error,       setError]       = useState(null);

  const pageSize = 20;

  // Autocomplete state — debounced fetch from /api/search/suggest
  const [suggestions, setSuggestions] = useState([]);
  const [showSuggest, setShowSuggest] = useState(false);
  const [suggestIdx,  setSuggestIdx]  = useState(-1);
  const [discoveryMode, setDiscoveryMode] = useState(false);
  const [uniqueMode,    setUniqueMode]    = useState(false);
  const [stemType,      setStemType]      = useState(initialStemType || null);
  const [genericMode,   setGenericMode]   = useState(false);
  const debounceRef = useRef(null);
  const fetchSeqRef = useRef(0);  // ignore stale autocomplete responses
  const authorDebounceRef = useRef(null);
  const authorFetchSeqRef = useRef(0);
  const [authorSuggestions, setAuthorSuggestions] = useState([]);
  const [showAuthorSuggest, setShowAuthorSuggest] = useState(false);
  const [authorSuggestIdx,  setAuthorSuggestIdx]  = useState(-1);

  // If a pre-filled query is passed (e.g. from rules panel), run it immediately
  useEffect(() => {
    if (initialQuery && apiReady && searchKind === 'attestation') {
      setTimeout(() => run(1, initialQuery, initialStemType || null), 0);
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialQuery, apiReady]);

  useEffect(() => {
    if (!apiReady || searchKind !== 'attestation') return;
    const trimmed = query.trim();
    if (!trimmed) {
      setSuggestions([]);
      setShowSuggest(false);
      return;
    }
    if (debounceRef.current) clearTimeout(debounceRef.current);
    debounceRef.current = setTimeout(async () => {
      const seq = ++fetchSeqRef.current;
      try {
        const params = { limit: SUGGESTION_LIMIT, source: discoveryMode ? 'all' : 'rules' };
        if (layer) params.layer = layer;
        const r = await suggest(apiBase, mode, trimmed, params);
        // Drop the response if a newer request was queued while this was in flight.
        if (seq !== fetchSeqRef.current) return;
        setSuggestions(r.suggestions || []);
        if (query.trim()) setShowSuggest(true);
      } catch {
        if (seq === fetchSeqRef.current) setSuggestions([]);
      }
    }, 150);
    return () => clearTimeout(debounceRef.current);
  }, [query, mode, layer, apiReady, apiBase, discoveryMode, searchKind]);

  useEffect(() => {
    if (!apiReady) return;
    const trimmed = poet.trim();
    if (trimmed.length < 2) {
      setAuthorSuggestions([]);
      setShowAuthorSuggest(false);
      return;
    }
    if (authorDebounceRef.current) clearTimeout(authorDebounceRef.current);
    authorDebounceRef.current = setTimeout(async () => {
      const seq = ++authorFetchSeqRef.current;
      try {
        const params = { limit: 24 };
        if (layer) params.layer = layer;
        if (centuryMin) params.century_min = centuryMin;
        if (centuryMax) params.century_max = centuryMax;
        const r = await suggestAuthors(apiBase, trimmed, params);
        if (seq !== authorFetchSeqRef.current) return;
        setAuthorSuggestions(r.suggestions || []);
        setShowAuthorSuggest(true);
      } catch {
        if (seq === authorFetchSeqRef.current) setAuthorSuggestions([]);
      }
    }, 160);
    return () => clearTimeout(authorDebounceRef.current);
  }, [poet, layer, centuryMin, centuryMax, apiReady, apiBase]);

  function pickSuggestion(value, suggestion = null) {
    setQuery(value);
    setShowSuggest(false);
    setSuggestIdx(-1);
    // Store stem_type from the selected rule so search can filter correctly
    setStemType(suggestion?.stem_type || null);
    // Trigger search immediately on pick
    setTimeout(() => run(1, value, suggestion?.stem_type || null), 0);
  }

  function onKeyDown(e) {
    if (!showSuggest || suggestions.length === 0) return;
    if (e.key === 'ArrowDown') {
      e.preventDefault();
      setSuggestIdx(i => Math.min(i + 1, suggestions.length - 1));
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      setSuggestIdx(i => Math.max(i - 1, -1));
    } else if (e.key === 'Enter' && suggestIdx >= 0) {
      e.preventDefault();
      pickSuggestion(suggestions[suggestIdx].value, suggestions[suggestIdx]);
    } else if (e.key === 'Escape') {
      setShowSuggest(false);
    }
  }

  function pickAuthor(value) {
    setPoet(value);
    setShowAuthorSuggest(false);
    setAuthorSuggestIdx(-1);
  }

  function onAuthorKeyDown(e) {
    if (!showAuthorSuggest || authorSuggestions.length === 0) return;
    if (e.key === 'ArrowDown') {
      e.preventDefault();
      setAuthorSuggestIdx(i => Math.min(i + 1, authorSuggestions.length - 1));
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      setAuthorSuggestIdx(i => Math.max(i - 1, -1));
    } else if (e.key === 'Enter' && authorSuggestIdx >= 0) {
      e.preventDefault();
      pickAuthor(authorSuggestions[authorSuggestIdx].value);
    } else if (e.key === 'Escape') {
      setShowAuthorSuggest(false);
    }
  }

  async function run(nextPage = 1, overrideQuery = null, overrideStemType = undefined, overrideGeneric = undefined) {
    const q = (overrideQuery ?? query).trim();
    if (!apiReady || !q) return;
    setShowSuggest(false);
    setLoading(true);
    setError(null);
    try {
      const activeStemType = overrideStemType !== undefined ? overrideStemType : stemType;
      const activeGeneric  = overrideGeneric  !== undefined ? overrideGeneric  : genericMode;
      const params = {
        layer: layer || undefined,
        century_min: centuryMin || undefined,
        century_max: centuryMax || undefined,
        poet: poet.trim() || undefined,
        page: nextPage,
        page_size: pageSize,
        stem_type: activeGeneric ? 'none' : (activeStemType || undefined),
        unique: (mode !== 'word' && uniqueMode) || undefined,
      };
      const result = mode === 'word'
        ? await wordAttestations(apiBase, q, params)
        : await searchAffix(apiBase, mode, q, params);
      setData(result);
      setPage(nextPage);
    } catch (e) {
      setError(e.message);
      setData(null);
    } finally {
      setLoading(false);
    }
  }

  function onSubmit(e) {
    e.preventDefault();
    run(1);
  }

  function changeSearchKind(kind) {
    setSearchKind(kind);
    setError(null);
    setLoading(false);
    if (kind === 'compound') {
      setShowSuggest(false);
    }
  }

  const totalPages = data ? Math.max(1, Math.ceil(data.total / pageSize)) : 1;

  return (
    <div className="search-panel">
      <div className="search-mode search-kind" dir="rtl" aria-label="نوع جستجو">
        {SEARCH_KINDS.map(k => (
          <button
            key={k.value}
            type="button"
            className={`mode-btn${searchKind === k.value ? ' active' : ''}`}
            onClick={() => changeSearchKind(k.value)}
          >
            {k.label}
          </button>
        ))}
      </div>

      {searchKind === 'compound' ? (
        <CompoundPanel
          apiReady={apiReady}
          apiBase={apiBase}
          onOpenCorpusWord={onOpenCorpusWord}
        />
      ) : (
      <>
      <form className="search-form" onSubmit={onSubmit}>
        <div className="search-row">
          <div className="search-mode">
            {MODES.map(m => (
              <button
                key={m.value}
                type="button"
                className={`mode-btn${mode === m.value ? ' active' : ''}`}
                onClick={() => setMode(m.value)}
              >
                {m.label}
              </button>
            ))}
          </div>

          <div className="search-input-wrap">
            <input
              className="search-input"
              type="text"
              placeholder={
                mode === 'suffix' ? 'پسوند فارسی، مثل نا یا گر' :
                mode === 'prefix' ? 'پیشوند فارسی، مثل بی یا هم' :
                'واژه فارسی، مثل روشنا'
              }
              value={query}
              onChange={e => { setQuery(e.target.value); setShowSuggest(true); setSuggestIdx(-1); }}
              onFocus={() => setShowSuggest(true)}
              onBlur={() => setTimeout(() => setShowSuggest(false), 120)}
              onKeyDown={onKeyDown}
              dir="rtl"
              autoComplete="off"
            />
            {showSuggest && suggestions.length > 0 && (
              <ul className="search-suggest" dir="rtl">
                {suggestions.map((s, i) => (
                  <li
                    key={`${s.source}-${s.value}-${s.rule_id || i}`}
                    className={`${i === suggestIdx ? 'active' : ''} suggest-${s.source}`}
                    onMouseDown={(e) => { e.preventDefault(); pickSuggestion(s.value, s); }}
                  >
                    <div className="suggest-line">
                      <span className="suggest-value">{s.value}</span>
                      {s.source === 'rules' && s.confidence && (
                        <span className={`suggest-badge suggest-badge--${s.confidence}`}>
                          {CONFIDENCE_LABEL[s.confidence] || s.confidence}
                        </span>
                      )}
                      {s.source === 'corpus' && (
                        <span className="suggest-badge suggest-badge--unknown">تأییدنشده</span>
                      )}
                      <span className="suggest-count">{fa(s.count)}</span>
                    </div>
                    {s.meaning && <div className="suggest-meaning">{s.meaning}</div>}
                  </li>
                ))}
              </ul>
            )}
          </div>

          <button
            className="search-submit"
            type="submit"
            disabled={!apiReady || !query.trim() || loading}
          >
            {loading ? '…' : 'جستجو'}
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
            type="number" min="1" max="21"
            placeholder="قرن از"
            value={centuryMin}
            onChange={e => setCenturyMin(e.target.value)}
          />
          <input
            className="search-num"
            type="number" min="1" max="21"
            placeholder="تا"
            value={centuryMax}
            onChange={e => setCenturyMax(e.target.value)}
          />

          <div className="search-author-wrap">
            <input
              className="search-text search-author"
              type="text"
              placeholder="شاعر / نویسنده"
              value={poet}
              onChange={e => { setPoet(e.target.value); setShowAuthorSuggest(true); setAuthorSuggestIdx(-1); }}
              onFocus={() => setShowAuthorSuggest(true)}
              onBlur={() => setTimeout(() => setShowAuthorSuggest(false), 120)}
              onKeyDown={onAuthorKeyDown}
              dir="rtl"
              autoComplete="off"
            />
            {showAuthorSuggest && authorSuggestions.length > 0 && (
              <ul className="search-suggest author-suggest" dir="rtl">
                {authorSuggestions.map((a, i) => (
                  <li
                    key={`${a.value}-${i}`}
                    className={i === authorSuggestIdx ? 'active' : ''}
                    onMouseDown={(e) => { e.preventDefault(); pickAuthor(a.value); }}
                  >
                    <div className="suggest-line">
                      <span className="suggest-value">{a.value}</span>
                      <span className="suggest-count">{fa(a.count)}</span>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </div>

          {mode !== 'word' && (
            <>
              <label className="discovery-toggle" title="نمایش رشته‌های پربسامد پیکره که هنوز به‌عنوان قاعده ثبت نشده‌اند">
                <input
                  type="checkbox"
                  checked={discoveryMode}
                  onChange={e => setDiscoveryMode(e.target.checked)}
                />
                <span>حالت کشف</span>
              </label>
              <label className="discovery-toggle" title="فقط یک نمونه به‌ازای هر واژهٔ یکتا">
                <input
                  type="checkbox"
                  checked={uniqueMode}
                  onChange={e => setUniqueMode(e.target.checked)}
                />
                <span>واژه‌های یکتا</span>
              </label>
            </>
          )}
        </div>
      </form>

      {!apiReady && (
        <div className="search-empty">برای جستجو ابتدا باید API بالا باشد.</div>
      )}
      {error && <div className="search-error">خطا: {error}</div>}

      {data && (
        <>
          <div className="search-summary" dir="rtl">
            <span className="summary-total">
              {fa(data.total)} {data.unique ? 'واژهٔ یکتا' : 'نتیجه'}
            </span>
            {stemType && !genericMode && (
              <span className="mode-badge mode-badge--rule">
                قانون‌محور
                <button className="mode-badge__clear" onClick={() => { setGenericMode(true); run(1, null, undefined, true); }} title="جستجوی عمومی">×</button>
              </span>
            )}
            {genericMode && (
              <span className="mode-badge mode-badge--generic">
                جستجوی عمومی
                <button className="mode-badge__clear" onClick={() => { setGenericMode(false); run(1, null, undefined, false); }} title="بازگشت به حالت قانون‌محور">↩</button>
              </span>
            )}
            {data.layers && Object.keys(data.layers).length > 0 && (
              <span className="summary-aggs">
                {Object.entries(data.layers).map(([k, v]) => (
                  <span key={k} className="agg-chip agg-chip--layer">{layerLabel(k)}: {fa(v)}</span>
                ))}
              </span>
            )}
            {data.centuries && Object.keys(data.centuries).length > 0 && (
              <span className="summary-aggs summary-centuries">
                {Object.entries(data.centuries)
                  .filter(([k]) => k !== 'unknown')
                  .sort(([a], [b]) => Number(a) - Number(b))
                  .map(([k, v]) => (
                    <span key={k} className="agg-chip agg-chip--century">ق{fa(k)}: {fa(v)}</span>
                  ))}
              </span>
            )}
          </div>

          <div className="kwic-results">
            {(data.results || []).map(hit => (
              <KwicRow key={hit.passage_id} hit={hit} />
            ))}
            {(!data.results || data.results.length === 0) && (
              <div className="search-empty">نتیجه‌ای یافت نشد.</div>
            )}
          </div>

          {!data.unique && data.total > pageSize && (
            <div className="search-pager" dir="rtl">
              <button
                disabled={page <= 1 || loading}
                onClick={() => run(page - 1)}
              >قبلی</button>
              <span>{page} از {totalPages}</span>
              <button
                disabled={page >= totalPages || loading}
                onClick={() => run(page + 1)}
              >بعدی</button>
            </div>
          )}
        </>
      )}
      </>
      )}
    </div>
  );
}

function layerLabel(layer) {
  return {
    classical_poetry: 'شعر کلاسیک',
    classical_prose:  'نثر کلاسیک',
    modern_standard:  'فارسی معیار',
    modern_news:      'خبری',
  }[layer] || layer;
}
