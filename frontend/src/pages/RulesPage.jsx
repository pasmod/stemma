import { useState } from 'react';
import { Link, useSearchParams, useNavigate } from 'react-router-dom';
import RulesPanel from '../components/RulesPanel.jsx';

export default function RulesPage({ apiBase, apiReady }) {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const [highlight, setHighlight] = useState(params.get('highlight') || null);

  function onSearchMorpheme(morpheme, morpheme_type, stem_type) {
    const mode = morpheme_type === 'word' ? 'word' : morpheme_type === 'prefix' ? 'prefix' : 'suffix';
    const qs = new URLSearchParams({ q: morpheme, mode });
    if (stem_type) qs.set('stem_type', stem_type);
    navigate(`/search?${qs}`);
  }

  return (
    <main className="module-page" dir="rtl">
      <div className="module-page__back">
        <Link to="/" className="back-link">← بازگشت به صفحه اصلی</Link>
      </div>
      <RulesPanel
        apiBase={apiBase}
        apiReady={apiReady}
        highlightRuleId={highlight}
        onHighlightDone={() => setHighlight(null)}
        onSearchMorpheme={onSearchMorpheme}
      />
    </main>
  );
}
