// Concordance row. Layout adapts to passage length:
//   • passage: full block, RTL, with match highlighted inline
//   • context_before / context_after: small muted lines underneath, each
//     truncated with ellipsis to stay on a single line
//   • meta row: layer chip, poet/book/century, source link
//
// This degrades gracefully for both Ganjoor couplets (short, one line) and
// Wikipedia paragraphs (long, wrap to several lines). The match colour and
// font weight ensure the keyword reads as the hit even when surrounded by
// dense text.

import { normalizeSourceUrl } from '../url.js';

function highlight(passage, matchWord) {
  if (!matchWord || !passage) return passage;
  const i = passage.indexOf(matchWord);
  if (i === -1) return passage;
  return (
    <>
      {passage.slice(0, i)}
      <mark className="kwic-mark">{matchWord}</mark>
      {passage.slice(i + matchWord.length)}
    </>
  );
}

const LAYER_LABEL = {
  classical_poetry: 'شعر کلاسیک',
  classical_prose:  'نثر کلاسیک',
  modern_standard:  'فارسی معیار',
  modern_news:      'خبری',
};

export default function KwicRow({ hit }) {
  const meta = [hit.poet, hit.book, hit.century ? `قرن ${hit.century}` : null]
    .filter(Boolean)
    .join(' · ');

  const bd = hit.breakdown;
  const sourceUrl = normalizeSourceUrl(hit.url);

  return (
    <article className="kwic-row" dir="rtl">
      {bd && (
        <div className="kwic-annotation">
          {/* Rule-result derivation: input → output (e.g. ساخت ← ساز) */}
          {bd.type === 'derivation' ? (
            <div className="kwic-breakdown kwic-breakdown--derivation">
              <span className="kwic-breakdown-word kwic-stem2-word">{bd.to}</span>
              <span className="kwic-breakdown-eq kwic-deriv-arrow">←</span>
              <span className="kwic-breakdown-stem">{bd.from}</span>
            </div>
          ) : (
            /* Word construction line: بن + پسوند = کلمه */
            <div className="kwic-breakdown">
              <span className="kwic-breakdown-stem">{bd.stem}</span>
              <span className="kwic-breakdown-plus">+</span>
              <span className="kwic-breakdown-morpheme">{bd.morpheme}</span>
              <span className="kwic-breakdown-eq">=</span>
              <span className="kwic-breakdown-word">{hit.match_word}</span>
            </div>
          )}

          {/* Kazem stem rule in corpus search: show بن یک → بن دو transformation */}
          {bd.type !== 'derivation' && bd.present_stem && bd.past_stem && hit.match_word === bd.past_stem && (() => {
            const presentSuffix = bd.present_stem.startsWith(bd.stem)
              ? bd.present_stem.slice(bd.stem.length)
              : null;
            return (
              <div className="kwic-breakdown kwic-breakdown--stem2">
                <span className="kwic-breakdown-stem">{bd.stem}</span>
                <span className="kwic-breakdown-plus">+</span>
                {presentSuffix !== null
                  ? <span className="kwic-breakdown-morpheme kwic-stem2-suffix">{presentSuffix}</span>
                  : <span className="kwic-stem2-suffix kwic-breakdown-morpheme">{bd.present_stem}</span>
                }
                <span className="kwic-breakdown-eq">=</span>
                <span className="kwic-breakdown-word kwic-stem2-word">{bd.present_stem}</span>
                <span className="kwic-stem2-label">بن دو</span>
              </div>
            );
          })()}

          {/* Verb paradigm line: مصدر / بن مضارع / بن ماضی */}
          {bd.infinitive && (
            <div className="kwic-paradigm">
              <span className="kwic-paradigm-item">
                <span className="kwic-paradigm-label">مصدر</span>
                <span className="kwic-paradigm-val">{bd.infinitive}</span>
              </span>
              <span className="kwic-paradigm-sep">·</span>
              <span className="kwic-paradigm-item">
                <span className="kwic-paradigm-label">بن دو</span>
                <span className="kwic-paradigm-val">{bd.present_stem}</span>
              </span>
              <span className="kwic-paradigm-sep">·</span>
              <span className="kwic-paradigm-item">
                <span className="kwic-paradigm-label">بن یک</span>
                <span className="kwic-paradigm-val">{bd.past_stem}</span>
              </span>
            </div>
          )}

          {/* Rule line: قانون «نده» — کننده / فاعل مضارع */}
          {hit.rule_meaning && (
            <div className="kwic-rule-tag">
              <span className="kwic-rule-label">قانون</span>
              <span className="kwic-rule-morpheme">«{bd.morpheme}»</span>
              <span className="kwic-rule-dash">—</span>
              <span className="kwic-rule-meaning">{hit.rule_meaning}</span>
            </div>
          )}
        </div>
      )}
      <div className="kwic-passage">
        {highlight(hit.passage, hit.match_word)}
      </div>

      {(hit.context_before || hit.context_after) && (
        <div className="kwic-context">
          {hit.context_before && (
            <div className="kwic-context-line">
              <span className="kwic-context-label">پیش:</span>
              <span className="kwic-context-text">{hit.context_before}</span>
            </div>
          )}
          {hit.context_after && (
            <div className="kwic-context-line">
              <span className="kwic-context-label">پس:</span>
              <span className="kwic-context-text">{hit.context_after}</span>
            </div>
          )}
        </div>
      )}

      <div className="kwic-meta">
        <span className={`kwic-layer kwic-layer--${hit.corpus_layer}`}>
          {LAYER_LABEL[hit.corpus_layer] || hit.corpus_layer}
        </span>
        {meta && <span className="kwic-source">{meta}</span>}
        {sourceUrl && (
          <a href={sourceUrl} target="_blank" rel="noreferrer" className="kwic-link">
            منبع ↗
          </a>
        )}
      </div>
    </article>
  );
}
