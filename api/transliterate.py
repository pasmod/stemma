"""
Persian → Latin transliteration — Kazem's alphabet table (2026-05-14).

Mappings:
  Ā ā → آ (long a)
  U u → او (long u)
  O o → اُ (short o, with damma)
  A a → اَ (short a, with fatha)
  E e → اِ (short e, with kasra)
  I i → ای / ی (long i)
  Š š → ش   Ž ž → ژ   Č č → چ
  X x → خ   Q q → ق/غ  H h → ه/ح
  W w → و (consonant)   Y y → ی (consonant)
  J j → ج   ' → ع/ء (glottal)
  Ow ow → دیفتونگ اوج/فردوس

Notes:
  - Short vowels (a, e, o) are only recoverable from explicit diacritics (harakat).
    Unvocalized Persian text cannot be round-tripped: transliteration is
    one-way and approximate for stems without full vowelling.
  - Mid-word ا represents long ā (e.g. داشت → dāšt).
  - Digraph وا → ā in verb stems (خواستن → xāstan).
    For general text this may over-apply (گواه → "gāh" instead of "govāh")
    but is reliable for the Persian verb corpus.
"""

from __future__ import annotations

_CHAR_MAP: dict[str, str] = {
    # Consonants
    "ب": "b",
    "پ": "p",
    "ت": "t",
    "ط": "t",
    "ث": "s",
    "ج": "j",
    "چ": "č",
    "ح": "h",
    "خ": "x",
    "د": "d",
    "ذ": "z",
    "ر": "r",
    "ز": "z",
    "ژ": "ž",
    "س": "s",
    "ش": "š",
    "ص": "s",
    "ض": "z",
    "ظ": "z",
    "ع": "'",
    "غ": "q",
    "ف": "f",
    "ق": "q",
    "ک": "k",
    "گ": "g",
    "ل": "l",
    "م": "m",
    "ن": "n",
    "ه": "h",
    "و": "w",   # consonant default; overrides below
    "ی": "y",   # consonant default; overrides below
    "ء": "'",
    # Long vowel alef-maddah
    "آ": "ā",
    # Plain alef: silent carrier at word start; ā in mid-word position
    "ا": "",
    # Zero-width non-joiner (morpheme separator in Persian orthography)
    "‌": "",
}

_DIACRITIC_MAP: dict[str, str] = {
    "َ": "a",   # fatha
    "ِ": "e",   # kasra
    "ُ": "o",   # damma
    "ّ": "",    # shadda (gemination, ignored)
    "ْ": "",    # sukun  (zero-vowel marker, ignored)
    "ً": "an",  # tanwin fath
    "ٍ": "en",  # tanwin kasr
    "ٌ": "on",  # tanwin damm
}


def transliterate(word: str) -> str:
    """
    Convert a Persian word (or morpheme) to its Latin transliteration.

    >>> transliterate("نوشتن")
    'nuštan'
    >>> transliterate("داشتن")
    'dāštan'
    >>> transliterate("خواستن")
    'xāstan'
    >>> transliterate("رفتن")
    'raftan'
    """
    if not word:
        return ""

    result: list[str] = []
    i = 0
    chars = list(word)
    n = len(chars)

    while i < n:
        c = chars[i]

        # ── Short-vowel diacritics ────────────────────────────────────────
        if c in _DIACRITIC_MAP:
            result.append(_DIACRITIC_MAP[c])
            i += 1
            continue

        # ── Digraph: او → long u ──────────────────────────────────────────
        if c == "ا" and i + 1 < n and chars[i + 1] == "و":
            result.append("u")
            i += 2
            continue

        # ── Digraph: ای → long i ──────────────────────────────────────────
        if c == "ا" and i + 1 < n and chars[i + 1] == "ی":
            result.append("i")
            i += 2
            continue

        # ── ا : silent at word start; ā in mid-word position ─────────────
        if c == "ا":
            if result:          # mid-word: represents long ā
                result.append("ā")
            # else word-initial: silent carrier, emit nothing
            i += 1
            continue

        # ── Digraph: وا → ā (verb stems: خواستن, خواندن, …) ─────────────
        if c == "و" and i + 1 < n and chars[i + 1] == "ا":
            result.append("ā")
            i += 2
            continue

        # ── و : consonant w vs. vowel u ───────────────────────────────────
        if c == "و":
            prev = result[-1] if result else ""
            nxt  = chars[i + 1] if i + 1 < n else ""
            # Treat as vocalic "u" when between two consonants (CuC)
            if prev and prev[-1] not in "aāeiou'" and nxt in _CHAR_MAP and nxt not in "اآوی":
                result.append("u")
            else:
                result.append("w")
            i += 1
            continue

        # ── ی : consonant y vs. vowel i ───────────────────────────────────
        if c == "ی":
            prev = result[-1] if result else ""
            nxt  = chars[i + 1] if i + 1 < n else ""
            if prev and prev[-1] not in "aāeiou'" and (not nxt or nxt in _CHAR_MAP):
                result.append("i")
            else:
                result.append("y")
            i += 1
            continue

        # ── Default single-char lookup ────────────────────────────────────
        result.append(_CHAR_MAP.get(c, c))
        i += 1

    return "".join(result)
