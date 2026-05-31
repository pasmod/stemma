import { useState } from 'react';
import { Link } from 'react-router-dom';
import NotationBar from '../components/NotationBar.jsx';
import InfinitiveAutocomplete from '../components/InfinitiveAutocomplete.jsx';
import { fetchStems } from '../api.js';

export default function StemsModulePage({ apiBase, apiReady }) {
  const [value,   setValue]   = useState('');
  const [result,  setResult]  = useState(null);
  const [error,   setError]   = useState(null);
  const [loading, setLoading] = useState(false);

  async function runLookup(inf) {
    const q = (inf || '').trim();
    if (!q || !apiReady) return;
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const r = await fetchStems(apiBase, q);
      setResult(r);
    } catch (e) {
      setError({ status: e.status, message: e.message, detail: e.detail });
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="module-page stems-module" dir="rtl">
      <div className="module-page__back">
        <Link to="/" className="back-link">← بازگشت به صفحه اصلی</Link>
      </div>
      <header className="module-page__header">
        <h1 className="module-page__title">استخراج بن</h1>
      </header>

      <NotationBar />

      <div className="stems-search">
        <InfinitiveAutocomplete
          apiBase={apiBase}
          apiReady={apiReady}
          value={value}
          onChange={setValue}
          onSubmit={runLookup}
          disabled={!apiReady}
        />
        <button
          className="stems-submit"
          onClick={() => runLookup(value)}
          disabled={!apiReady || !value.trim() || loading}
        >
          {loading ? '…' : 'استخراج'}
        </button>
      </div>

      {!apiReady && (
        <div className="stems-message">API در دسترس نیست.</div>
      )}

      {loading && <div className="stems-message">در حال استخراج…</div>}

      {result && !loading && (
        <div className="stems-result">
          <div className="stems-row">
            <StemChip label="بن یک" persian={result.stem1} latin={result.stem1_latin} />
            <StemChip label="بن دو" persian={result.stem2} latin={result.stem2_latin} />
          </div>
          {result.rule && (
            <div className="stems-rule">
              {result.rule === 'exception' ? (
                <span className="stems-rule__note">
                  این فعل استثنا است — بن آن دستی توسط کاظم تأیید شده.
                </span>
              ) : (
                <Link
                  to={`/rules?highlight=kazem-stem-${result.rule}`}
                  className="stems-rule__link"
                >
                  مشاهدهٔ دستور اعمال‌شده ({ruleLabel(result.rule)}) ←
                </Link>
              )}
            </div>
          )}
        </div>
      )}

      {error && !loading && (
        <div className="stems-error" role="alert">
          <div className="stems-error__icon" aria-hidden="true">!</div>
          <div className="stems-error__body">
            {error.status === 422 ? (
              <>
                <div className="stems-error__title">
                  {error.detail?.message || 'بر اساس ۹ قاعده و جدول استثناهای کاظم، بن این فعل قابل استخراج نیست.'}
                </div>
                <div className="stems-error__hint">
                  این فعل ممکن است نامنظم باشد و در جدول استثناهای کاظم نیست. به کاظم اطلاع دهید تا قاعدهٔ آن تعریف شود.
                </div>
              </>
            ) : error.status === 400 ? (
              <div className="stems-error__title">
                ورودی نامعتبر — مصدر باید به ن ختم شود.
              </div>
            ) : (
              <div className="stems-error__title">خطا: {error.message}</div>
            )}
          </div>
        </div>
      )}
    </main>
  );
}

function ruleLabel(r) {
  if (r === 'exception') return 'استثنا (دستی)';
  if (r === 'unknown')   return 'نامشخص';
  const fa = Number(r).toLocaleString('fa-IR');
  return `قاعدهٔ ${fa}`;
}

function StemChip({ label, persian, latin }) {
  return (
    <div className="stem-chip">
      <div className="stem-chip__label">{label}</div>
      <div className="stem-chip__persian">{persian}</div>
      {latin && <div className="stem-chip__latin">{latin}</div>}
    </div>
  );
}
