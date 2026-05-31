import { useMemo } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import SearchPanel from '../components/SearchPanel.jsx';

export default function SearchPage({ apiBase, apiReady }) {
  const [params] = useSearchParams();
  const initialQuery    = params.get('q') || undefined;
  const initialMode     = params.get('mode') || undefined;
  const initialStemType = params.get('stem_type') || undefined;
  // Force remount when query params change so SearchPanel re-runs its init effect.
  const key = useMemo(
    () => `${initialQuery || ''}|${initialMode || ''}|${initialStemType || ''}`,
    [initialQuery, initialMode, initialStemType]
  );

  return (
    <main className="module-page" dir="rtl">
      <div className="module-page__back">
        <Link to="/" className="back-link">← بازگشت به صفحه اصلی</Link>
      </div>
      <SearchPanel
        key={key}
        apiBase={apiBase}
        apiReady={apiReady}
        initialQuery={initialQuery}
        initialMode={initialMode}
        initialStemType={initialStemType}
      />
    </main>
  );
}
