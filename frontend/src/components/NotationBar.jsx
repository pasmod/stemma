// Kazem's full Latin alphabet for Persian. Order follows the document:
// long vowels → short vowels → diphthong → consonants (in alphabetical
// order of the Persian letter).
const NOTATION_ENTRIES = [
  // Vowels
  { sym: 'Ā ā',   desc: 'آ — مصوت بلند' },
  { sym: 'U u',   desc: 'او / و — مصوت بلند' },
  { sym: 'I i',   desc: 'ای / ی — مصوت بلند' },
  { sym: 'A a',   desc: 'اَ — فتحه (مصوت کوتاه)' },
  { sym: 'E e',   desc: 'اِ — کسره (مصوت کوتاه)' },
  { sym: 'O o',   desc: 'اُ — ضمه (مصوت کوتاه)' },
  { sym: 'Ow ow', desc: 'دیفتونگ — اوج، فردوس' },
  // Consonants
  { sym: 'B b',   desc: 'ب' },
  { sym: 'P p',   desc: 'پ' },
  { sym: 'T t',   desc: 'ت / ط' },
  { sym: 'D d',   desc: 'د' },
  { sym: 'J j',   desc: 'ج' },
  { sym: 'Č č',   desc: 'چ' },
  { sym: 'H h',   desc: 'ه / ح' },
  { sym: 'X x',   desc: 'خ' },
  { sym: 'R r',   desc: 'ر' },
  { sym: 'Z z',   desc: 'ز / ض / ظ / ذ' },
  { sym: 'S s',   desc: 'س / ص / ث' },
  { sym: 'Š š',   desc: 'ش' },
  { sym: 'Ž ž',   desc: 'ژ' },
  { sym: 'F f',   desc: 'ف' },
  { sym: 'Q q',   desc: 'ق / غ' },
  { sym: 'K k',   desc: 'ک' },
  { sym: 'G g',   desc: 'گ' },
  { sym: 'L l',   desc: 'ل' },
  { sym: 'M m',   desc: 'م' },
  { sym: 'N n',   desc: 'ن' },
  { sym: 'W w',   desc: 'و — همخوان' },
  { sym: 'Y y',   desc: 'ی — همخوان' },
  { sym: "'",     desc: "ع / ء — انسداد حنجره" },
];

export default function NotationBar() {
  return (
    <details className="notation-bar">
      <summary>
        <span>راهنمای نشانه‌گذاری</span>
        <small>سیستم لاتین‌نویسی کاظم</small>
      </summary>
      <div className="notation-grid">
        {NOTATION_ENTRIES.map(n => (
          <div key={n.sym} className="notation-item">
            <span className="notation-sym">{n.sym}</span>
            <span className="notation-desc">{n.desc}</span>
          </div>
        ))}
      </div>
    </details>
  );
}
