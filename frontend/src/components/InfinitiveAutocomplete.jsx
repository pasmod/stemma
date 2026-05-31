import { useEffect, useRef, useState } from 'react';
import { fetchInfinitiveSuggestions } from '../api.js';

const fa = n => Number(n).toLocaleString('fa-IR');

export default function InfinitiveAutocomplete({ apiBase, apiReady, value, onChange, onSubmit, disabled, placeholder = 'مصدر فارسی، مثل کردن' }) {
  const [suggestions, setSuggestions] = useState([]);
  const [topList,     setTopList]     = useState([]);
  const [open,        setOpen]        = useState(false);
  const [idx,         setIdx]         = useState(-1);
  const debounceRef = useRef(null);
  const seqRef      = useRef(0);
  // After picking a suggestion we set this so the value-change effect knows
  // not to reopen the dropdown.  Cleared on next user keystroke / focus.
  const suppressOpenRef = useRef(false);

  // Preload the top-N infinitives so the dropdown opens instantly on focus
  // even before the user has typed anything.
  useEffect(() => {
    if (!apiReady) return;
    let cancelled = false;
    (async () => {
      try {
        const r = await fetchInfinitiveSuggestions(apiBase, '', 500);
        if (cancelled) return;
        setTopList(r.suggestions || []);
      } catch {}
    })();
    return () => { cancelled = true; };
  }, [apiReady, apiBase]);

  useEffect(() => {
    if (!apiReady) return;
    const q = value.trim();
    if (!q) {
      // No query → show the preloaded top list (but don't force-open it;
      // dropdown only opens on user focus/click).
      setSuggestions(topList);
      return;
    }
    if (debounceRef.current) clearTimeout(debounceRef.current);
    debounceRef.current = setTimeout(async () => {
      const seq = ++seqRef.current;
      try {
        const r = await fetchInfinitiveSuggestions(apiBase, q, 500);
        if (seq !== seqRef.current) return;
        setSuggestions(r.suggestions || []);
        if (suppressOpenRef.current) {
          suppressOpenRef.current = false;
        } else {
          setOpen(true);
        }
        setIdx(-1);
      } catch {
        if (seq === seqRef.current) setSuggestions([]);
      }
    }, 200);
    return () => clearTimeout(debounceRef.current);
  }, [value, apiReady, apiBase, topList]);

  function pick(s) {
    suppressOpenRef.current = true;
    setOpen(false);
    setIdx(-1);
    onChange(s.value);
    onSubmit?.(s.value);
  }

  function onKeyDown(e) {
    if (e.key === 'ArrowDown') {
      if (!open && suggestions.length) { setOpen(true); return; }
      e.preventDefault();
      setIdx(i => Math.min(i + 1, suggestions.length - 1));
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      setIdx(i => Math.max(i - 1, -1));
    } else if (e.key === 'Enter') {
      e.preventDefault();
      if (open && idx >= 0 && suggestions[idx]) {
        pick(suggestions[idx]);
      } else if (value.trim()) {
        suppressOpenRef.current = true;
        setOpen(false);
        onSubmit?.(value.trim());
      }
    } else if (e.key === 'Escape') {
      setOpen(false);
    }
  }

  function handleInputChange(e) {
    suppressOpenRef.current = false;
    onChange(e.target.value);
  }

  return (
    <div className="infinitive-autocomplete">
      <input
        type="text"
        className="infinitive-input"
        value={value}
        placeholder={placeholder}
        onChange={handleInputChange}
        onFocus={() => { suppressOpenRef.current = false; if (suggestions.length || topList.length) setOpen(true); }}
        onClick={() => { suppressOpenRef.current = false; if (suggestions.length || topList.length) setOpen(true); }}
        onBlur={() => setTimeout(() => setOpen(false), 150)}
        onKeyDown={onKeyDown}
        disabled={disabled}
        dir="rtl"
        autoComplete="off"
      />
      {open && suggestions.length > 0 && (
        <ul className="infinitive-suggest" dir="rtl">
          {suggestions.map((s, i) => (
            <li
              key={s.value}
              className={i === idx ? 'active' : ''}
              onMouseDown={e => { e.preventDefault(); pick(s); }}
            >
              <span className="infinitive-suggest__value">{s.value}</span>
              <span className="infinitive-suggest__count">{fa(s.count)}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
