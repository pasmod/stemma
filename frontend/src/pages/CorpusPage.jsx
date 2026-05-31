import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { fetchCorpusStats } from '../api.js';

const fa = n => Number(n).toLocaleString('fa-IR');

export default function CorpusPage({ apiBase, apiReady }) {
  const [stats, setStats]     = useState(null);
  const [error, setError]     = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!apiReady) return;
    let cancelled = false;
    (async () => {
      try {
        const d = await fetchCorpusStats(apiBase);
        if (!cancelled) setStats(d);
      } catch (e) {
        if (!cancelled) setError(String(e.message || e));
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => { cancelled = true; };
  }, [apiBase, apiReady]);

  return (
    <main className="module-page" dir="rtl">
      <div className="module-page__back">
        <Link to="/" className="back-link">← بازگشت به صفحه اصلی</Link>
      </div>
      <header className="module-page__header">
        <h1 className="module-page__title">پیکرهٔ سیستم</h1>
        <p className="module-page__sub">داده‌ها و آمار پیکره‌ای که هم‌اکنون در سیستم استفاده می‌شود.</p>
      </header>

      {loading && <p className="corpus-empty">در حال بارگیری…</p>}
      {error && <p className="corpus-empty corpus-empty--error">خطا در بارگیری: {error}</p>}

      {stats && (
        <>
          {(stats.sources?.length ?? 0) > 0 && (
            <section className="corpus-section">
              <h2 className="corpus-section__title">منابع داده</h2>
              <div className="corpus-sources">
                {stats.sources.map(s => (
                  <article key={s.id} className="corpus-source-card">
                    <div className="corpus-source-card__head">
                      <h3 className="corpus-source-card__name">{s.name}</h3>
                      {s.url && (
                        <a className="corpus-source-card__url" href={s.url} target="_blank" rel="noreferrer">
                          {s.url.replace(/^https?:\/\//, '')}
                        </a>
                      )}
                    </div>
                    <p className="corpus-source-card__label">{s.label}</p>
                    <dl className="corpus-source-card__metrics">
                      <div><dt>بیت</dt><dd>{fa(s.verses)}</dd></div>
                      <div><dt>شعر</dt><dd>{fa(s.poems)}</dd></div>
                      <div><dt>شاعر</dt><dd>{fa(s.poets)}</dd></div>
                      <div><dt>کتاب/مجموعه</dt><dd>{fa(s.books)}</dd></div>
                    </dl>
                  </article>
                ))}
              </div>
            </section>
          )}

          <section className="corpus-section">
            <h2 className="corpus-section__title">پیکره</h2>
            <div className="corpus-stats">
              <Stat label="کل بیت‌ها" value={fa(stats.passages?.total ?? 0)} />
              <Stat label="لایه‌های پیکره" value={fa(stats.passages?.by_layer?.length ?? 0)} />
            </div>
            {(stats.passages?.by_layer?.length ?? 0) > 0 && (
              <table className="corpus-table">
                <thead><tr><th>لایه</th><th>تعداد بیت‌ها</th></tr></thead>
                <tbody>
                  {stats.passages.by_layer.map(b => (
                    <tr key={b.key}><td>{layerLabel(b.key)}</td><td>{fa(b.count)}</td></tr>
                  ))}
                </tbody>
              </table>
            )}
          </section>

          <section className="corpus-section">
            <h2 className="corpus-section__title">مصدرها</h2>
            <div className="corpus-stats">
              <Stat label="کل وقوع مصدرها" value={fa(stats.infinitives?.total_tokens ?? 0)} />
              <Stat label="مصدرهای یکتا" value={fa(stats.infinitives?.unique ?? 0)} />
            </div>
            {(stats.infinitives?.top?.length ?? 0) > 0 && (
              <>
                <h3 className="corpus-subsection">مصدرهای پربسامد</h3>
                <table className="corpus-table">
                  <thead><tr><th>مصدر</th><th>تعداد</th></tr></thead>
                  <tbody>
                    {stats.infinitives.top.map(v => (
                      <tr key={v.value}><td className="corpus-table__word">{v.value}</td><td>{fa(v.count)}</td></tr>
                    ))}
                  </tbody>
                </table>
              </>
            )}
          </section>

          <section className="corpus-section">
            <h2 className="corpus-section__title">فعل‌های استخراج‌شده</h2>
            <div className="corpus-stats">
              <Stat label="کل فعل‌ها (بن یک + بن دو)" value={fa(stats.verbs?.total ?? 0)} />
            </div>
            {(stats.verbs?.by_rule?.length ?? 0) > 0 && (
              <>
                <h3 className="corpus-subsection">توزیع قاعدهٔ کاظم</h3>
                <table className="corpus-table">
                  <thead><tr><th>قاعده</th><th>تعداد فعل</th></tr></thead>
                  <tbody>
                    {stats.verbs.by_rule.map(r => (
                      <tr key={r.rule}>
                        <td>{ruleLabel(r.rule)}</td>
                        <td>{fa(r.count)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </>
            )}
          </section>

          <section className="corpus-section">
            <h2 className="corpus-section__title">دستورهای ذخیره‌شده</h2>
            <div className="corpus-stats">
              <Stat label="کل دستورها" value={fa(stats.rules?.total ?? 0)} />
            </div>
            {(stats.rules?.by_category?.length ?? 0) > 0 && (
              <table className="corpus-table">
                <thead><tr><th>دسته</th><th>تعداد</th></tr></thead>
                <tbody>
                  {stats.rules.by_category.map(r => (
                    <tr key={r.category}>
                      <td>{categoryLabel(r.category)}</td>
                      <td>{fa(r.count)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </section>
        </>
      )}
    </main>
  );
}

function Stat({ label, value }) {
  return (
    <div className="corpus-stat">
      <div className="corpus-stat__value">{value}</div>
      <div className="corpus-stat__label">{label}</div>
    </div>
  );
}

function layerLabel(k) {
  return { classical_poetry: 'شعر کلاسیک', wikipedia: 'ویکی‌پدیا', wikisource: 'ویکی‌نبشته', miras: 'میراث' }[k] || k;
}

function ruleLabel(k) {
  if (k === 'exception') return 'استثنا (دستی)';
  if (k === 'unknown')   return 'نامشخص';
  return `قاعدهٔ ${fa(k)}`;
}

function categoryLabel(k) {
  return { 'kazem-stem': 'قواعد کاظم — استخراج بن', 'sample-derivation': 'نمونه‌های مشتق‌سازی', 'other': 'سایر' }[k] || k;
}
