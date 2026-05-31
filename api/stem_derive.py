"""Persian verb stem derivation — Kazem's rules (2026-05-14).

Rules 1-9 operate on the Latin transliteration; Persian output is derived
in parallel from the same character positions.
"""

from __future__ import annotations
import json
from functools import lru_cache
from pathlib import Path
from api.transliterate import transliterate

_DATA_DIR = Path(__file__).resolve().parent.parent / "data"


@lru_cache(maxsize=1)
def _infinitive_latin_map() -> dict[str, str]:
    """Load the manually-curated Latin infinitive table.

    Entries starting with '?' are uncertain and ignored at lookup time so the
    auto-transliterator handles them — these need verification by Kazem.
    """
    path = _DATA_DIR / "infinitives_latin.json"
    if not path.exists():
        return {}
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)
    return {
        k: v for k, v in raw.items()
        if not k.startswith("_") and isinstance(v, str) and not v.startswith("?")
    }

_VOWELS: frozenset[str] = frozenset("aāeiou")


def _is_consonant(ch: str) -> bool:
    return ch not in _VOWELS


def _apply_subrules(base_lat: str, base_per: str) -> tuple[str, str]:
    """Apply sub-rules 1-4 and 2-4: consonant+ā/a → append h; consonant+o → o→u."""
    if len(base_lat) >= 2:
        last, penult = base_lat[-1], base_lat[-2]
        if _is_consonant(penult):
            if last in ("ā", "a"):
                return base_lat + "h", base_per + "ه"
            if last == "o":
                return base_lat[:-1] + "u", base_per + "و"
    return base_lat, base_per


# Exceptions verified by Kazem. stem2=None when present stem is unknown.
_EXCEPTIONS: dict[str, tuple[str, str | None]] = {
    # Rule 2 (-id) exceptions
    "آفریدن":   ("آفرید",  "آفرین"),
    "گزیدن":    ("گزید",   "گزین"),
    "شنیدن":    ("شنید",   "شنو"),
    "دیدن":     ("دید",    "بین"),
    "چیدن":     ("چید",    "چین"),

    # Rule 3 (-d) exceptions
    "آزردن":    ("آزرد",   "آزار"),
    "آمدن":     ("آمد",    "آ"),
    "بردن":     ("برد",    "بر"),
    "درودن":    ("درود",   "درو"),
    "زدن":      ("زد",     "زن"),
    "شدن":      ("شد",     "شو"),
    "کردن":     ("کرد",    "کن"),
    "مردن":     ("مرد",    "میر"),

    # Rule 4 (-st) exceptions
    "بستن":     ("بست",    "بند"),
    "پیوستن":   ("پیوست",  "پیوند"),
    "خاستن":    ("خاست",   "خیز"),
    "شکستن":    ("شکست",   "شکن"),
    "نگریستن":  ("نگریست", "نگر"),
    "گسستن":    ("گسست",   "گسل"),
    "نشستن":    ("نشست",   "نشین"),

    # Rule 5 (-ād) exceptions
    "دادن":     ("داد",    "ده"),
    "گشادن":    ("گشاد",   "گشای"),   # Kazem: follows Rule 4 pattern
    "زادن":     ("زاد",    "زا"),

    # Rule 6 (-xt) exceptions
    "شناختن":   ("شناخت",  "شناس"),
    "فروختن":   ("فروخت",  "فروش"),
    "گسیختن":   ("گسیخت",  "گسل"),
    "پختن":     ("پخت",    "پز"),

    # Rule 7 (-ud) exceptions
    "بودن":     ("بود",    "بو"),

    # Rule 8 (-št) exceptions
    "رشتن":     ("رشت",    "ریس"),    # رِشتن
    "گشتن":     ("گشت",    "گرد"),
    "نوشتن":    ("نوشت",   "نویس"),
    "افراشتن":  ("افراشت", "افروز"),

    # Rule 4 additional exceptions (cross-checked against verbs.json)
    "برخاستن":  ("برخاست", "برخیز"),
    "جستن":     ("جست",    "جو"),
    "رستن":     ("رست",    "رو"),
    "آراستن":   ("آراست",  "آرا"),
    "پیراستن":  ("پیراست", "پیرا"),

    # Rule 8 exceptions (-št pattern, but the consonant change isn't ش→ر)
    "کشتن":     ("کشت",    "کش"),       # past košt, present koš (≠ kor)
    "هشتن":     ("هشت",    "هل"),       # past hešt, present hel
    "سرشتن":    ("سرشت",   "سرشت"),    # denominal from noun سرشت
    "بازگشتن":  ("بازگشت", "بازگرد"),   # like گشت/گرد with prefix باز
    "برگشتن":   ("برگشت",  "برگرد"),    # like گشت/گرد with prefix بر

    # Rule 9 (-ft) exception — also has alternate present stem خواب
    "خفتن":     ("خفت",    "خسب"),       # past xoft, present xosb (alt: xāb)

    # Rule 3 (-d) exception: present stem has long ā, not the auto-derived
    # short vowel.
    "سپردن":    ("سپرد",   "سپار"),

    # Rule 4 exception (-st pattern, but stem2 is the long-u form)
    "شستن":     ("شست",    "شو"),       # past šost, present šu

    # Rule 9 (-ft) exceptions — ف stays (no f→b change)
    "بافتن":    ("بافت",   "باف"),
    "شکفتن":    ("شکفت",   "شکف"),

    # Rule 9 (-ft) exceptions — other irregular changes
    "آشفتن":    ("آشفت",   "آشوب"),
    "رُفتن":    ("رُفت",   "روب"),
    "رفتن":     ("رفت",    "رو"),
    "سفتن":     ("سفت",    "سنب"),    # سُفتن
    "گرفتن":    ("گرفت",   "گیر"),
    "گفتن":     ("گفت",    "گو"),
    "نهفتن":    ("نهفت",   None),     # Kazem: "؟" — present stem unknown
}


# Latin overrides for exceptions; fallback is the auto-transliterator.
_EXCEPTION_LATIN: dict[str, tuple[str | None, str | None]] = {
    "کردن":    ("kard",    "kon"),
    "رفتن":    ("raft",    "row"),
    "گفتن":    ("goft",    "gu"),
    "دیدن":    ("did",     "bin"),
    "شدن":     ("šod",     "šu"),
    "خوردن":   ("xord",    "xor"),
    "بردن":    ("bord",    "bar"),
    "زدن":     ("zad",     "zan"),
    "دادن":    ("dād",     "deh"),
    "گرفتن":   ("gereft",  "gir"),
    "داشتن":   ("dāšt",    "dār"),
    "آمدن":    ("āmad",    "ā"),
    "بودن":    ("bud",     "bow"),
    "ساختن":   ("sāxt",    "sāz"),
    "سوختن":   ("suxt",    "suz"),
    "پختن":    ("poxt",    "paz"),
    "نوشتن":   ("newešt",  "newis"),
    "شناختن":  ("šenāxt",  "šenās"),
    "بستن":    ("bast",    "band"),
    "نشستن":   ("nešast",  "nešin"),
    "شکستن":   ("šekast",  "šekan"),
    "خاستن":   ("xāst",    "xiz"),
    "برخاستن": ("barxāst", "barxiz"),
    "آفریدن":  ("āfarid",  "āfarin"),
    "گزیدن":   ("gozid",   "gozin"),
    "شنیدن":   ("šenid",   "šenow"),
    "چیدن":    ("čid",     "čin"),
    "مردن":    ("mord",    "mir"),
    "گشتن":    ("gašt",    "gard"),
    "انداختن": ("andāxt",  "andāz"),
    "فروختن":  ("foruxt",  "foruš"),
    "گذشتن":   ("gozašt",  "gozar"),
    "آراستن":  ("ārāst",   "ārā"),
    "پیراستن": ("pirāst",  "pirā"),
    "آشفتن":   ("āšoft",   "āšub"),
    "آزردن":   ("āzord",   "āzār"),
    "بافتن":   ("bāft",    "bāf"),
    "کشتن":    ("košt",    "koš"),
    "هشتن":    ("hešt",    "hel"),
    "شستن":    ("šost",    "šu"),
    "سرشتن":   ("serešt",  "serešt"),
    "بازگشتن": ("bāzgašt", "bāzgard"),
    "برگشتن":  ("bargašt", "bargard"),
    "سپردن":   ("sepord",  "sepār"),
    "خفتن":    ("xoft",    "xosb"),
    # 15 additional exceptions — Kazem to confirm
    "افراشتن": ("afrāšt",  "afruz"),
    "جستن":    ("jast",    "ju"),
    "درودن":   ("derow",   "derow"),
    "رستن":    ("rast",    "row"),
    "رشتن":    ("rešt",    "ris"),
    "رُفتن":   ("roft",    "rub"),
    "زادن":    ("zād",     "zā"),
    "سفتن":    ("soft",    "somb"),
    "شکفتن":   ("šekoft",  "šekof"),
    "نهفتن":   ("nehoft",  None),
    "نگریستن": ("negarist", "negar"),
    "پیوستن":  ("peywast", "peywand"),
    "گسستن":   ("gosast",  "gosal"),
    "گسیختن":  ("gosixt",  "gosal"),
    "گشادن":   ("gošād",   "gošāy"),
}


def derive_stems(infinitive: str) -> dict:
    """
    Derive بن اول (stem1/past stem) and بن دوم (stem2/present stem).

    Examples:
      derive_stems("داشتن")  → stem1="داشت"/dāšt,  stem2="دار"/dār,  rule="8"
      derive_stems("سوختن")  → stem1="سوخت"/suxt,  stem2="سوز"/suz,  rule="6"
      derive_stems("خواستن") → stem1="خواست"/xāst, stem2="خواه"/xāh, rule="4"
      derive_stems("نوشتن")  → rule="exception"
    """
    infinitive = infinitive.strip()

    if infinitive in _EXCEPTIONS:
        s1p, s2p = _EXCEPTIONS[infinitive]
        s1l_override, s2l_override = _EXCEPTION_LATIN.get(infinitive, (None, None))
        return {
            "stem1":       s1p,
            "stem2":       s2p,
            "stem1_latin": s1l_override if s1l_override is not None else transliterate(s1p),
            "stem2_latin": s2l_override if s2l_override is not None else (transliterate(s2p) if s2p else None),
            "rule":        "exception",
        }

    curated = _infinitive_latin_map().get(infinitive)
    if curated:
        lat = curated
    else:
        lat = transliterate(infinitive)

    if lat.endswith("an"):
        stem1_lat = lat[:-2]
    elif lat.endswith("n"):
        stem1_lat = lat[:-1]
    else:
        raise ValueError(
            f"Not a valid Persian infinitive (must end in ن): {infinitive!r}"
        )

    stem1_per = infinitive[:-1]

    # Rules 2, 7, 5 must be checked before the generic -d rule (Rule 3).
    if stem1_lat.endswith("id") and len(stem1_lat) > 2:
        base_lat = stem1_lat[:-2]
        base_per = stem1_per[:-2]
        s2l, s2p = _apply_subrules(base_lat, base_per)
        return _result(stem1_per, s2p, stem1_lat, s2l, "2")

    if stem1_lat.endswith("ud") and len(stem1_lat) > 2:
        base_lat = stem1_lat[:-2]
        base_per = stem1_per[:-2]
        return _result(stem1_per, base_per + "ا", stem1_lat, base_lat + "ā", "7")

    if stem1_lat.endswith("ād") and len(stem1_lat) > 2:
        base_lat = stem1_lat[:-2]
        base_per = stem1_per[:-2]
        return _result(stem1_per, base_per, stem1_lat, base_lat, "5")

    if stem1_lat.endswith("d") and len(stem1_lat) > 1:
        base_lat = stem1_lat[:-1]
        base_per = stem1_per[:-1]
        s2l, s2p = _apply_subrules(base_lat, base_per)
        return _result(stem1_per, s2p, stem1_lat, s2l, "3")

    # Rules 8 and 9 before Rule 4 (-st).
    if stem1_lat.endswith("št") and len(stem1_lat) > 2:
        base_lat = stem1_lat[:-2] + "r"
        base_per = stem1_per[:-2] + "ر"
        return _result(stem1_per, base_per, stem1_lat, base_lat, "8")

    if stem1_lat.endswith("ft") and len(stem1_lat) > 2:
        base_lat = stem1_lat[:-2] + "b"
        base_per = stem1_per[:-2] + "ب"
        return _result(stem1_per, base_per, stem1_lat, base_lat, "9")

    if stem1_lat.endswith("xt") and len(stem1_lat) > 2:
        base_lat = stem1_lat[:-2] + "z"
        base_per = stem1_per[:-2] + "ز"
        return _result(stem1_per, base_per, stem1_lat, base_lat, "6")

    if stem1_lat.endswith("st") and len(stem1_lat) > 2:
        # Verbs like توانستن carry a short "e" before -st in Latin; strip it
        # so the Latin stem2 aligns with the Persian form.
        if stem1_lat.endswith("est") and len(stem1_lat) > 3:
            base_lat = stem1_lat[:-3]
        else:
            base_lat = stem1_lat[:-2]
        base_per = stem1_per[:-2]
        s2l, s2p = _apply_subrules(base_lat, base_per)
        return _result(stem1_per, s2p, stem1_lat, s2l, "4")

    return _result(stem1_per, None, stem1_lat, None, "unknown")


def _result(s1p: str, s2p: str | None, s1l: str, s2l: str | None, rule: str) -> dict:
    return {
        "stem1":       s1p,
        "stem2":       s2p,
        "stem1_latin": s1l,
        "stem2_latin": s2l,
        "rule":        rule,
    }
