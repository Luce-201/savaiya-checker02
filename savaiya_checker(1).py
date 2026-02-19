"""
सवैया छंद जाँचक — Savaiya Meter Checker
==========================================
A Streamlit tool to check whether a given verse (1–4 lines in Devanagari)
conforms to one of the major Savaiya (सवैया) meters.

HOW THE ANALYSIS WORKS
-----------------------
1. The input is split into individual syllables (varnas / वर्ण).
2. Each syllable is classified as:
      लघु (L / 1) — short / light syllable
      गुरु (G / 2) — long / heavy syllable
3. The sequence of L/G is compared against the chosen Savaiya pattern.
4. Any mismatch is highlighted in red; missing/extra syllables are flagged.

RULES FOR LAGHU / GURU
-----------------------
A syllable is GURU (G) if:
  • It contains a long vowel: आ ई ऊ ए ऐ ओ औ (and their matra equivalents)
  • It contains an anusvara (ं) or visarga (ः) or chandrabindu (ँ)
  • It has a short vowel but is followed by a conjunct consonant cluster
    (this is called "sanyog se guru" / heavy-by-position)

Otherwise it is LAGHU (L).

SAVAIYA TYPES IMPLEMENTED
--------------------------
1. मत्त सवैया (Matta) — 7 × Ra-gana (GLG) + G G  = 23 varnas
2. सुरत सवैया (Surat) — 7 × Sa-gana (LLG) + G    = 22 varnas
3. किरात सवैया (Kirat) — 7 × Ya-gana (LGG) + G   = 22 varnas
4. दुर्मिल सवैया (Durmil) — 8 × Na-gana (LLL)    = 24 varnas
"""

import streamlit as st

# ─────────────────────────────────────────────────────────────────────────────
# SECTION 1 — DEVANAGARI CHARACTER CONSTANTS
# ─────────────────────────────────────────────────────────────────────────────

HALANT        = '\u094D'   # ्  (virama — kills the inherent vowel of a consonant)
ANUSVARA      = '\u0902'   # ं
CHANDRABINDU  = '\u0901'   # ँ
VISARGA       = '\u0903'   # ः
NUKTA         = '\u093C'   # ़  (nukta — used in borrowed sounds like ज़, क़ etc.)

# Vowel marks (mātrās) that are SHORT:  ि  ु  ृ
SHORT_VOWEL_MARKS = {'\u093F', '\u0941', '\u0943'}

# Independent short vowels: अ  इ  उ  ऋ
SHORT_INDEPENDENT_VOWELS = {'\u0905', '\u0907', '\u0909', '\u090B'}


def is_consonant(ch: str) -> bool:
    """True for standard Devanagari consonants (includes nukta variants)."""
    cp = ord(ch)
    return (0x0915 <= cp <= 0x0939) or (0x0958 <= cp <= 0x095F)


def is_independent_vowel(ch: str) -> bool:
    """True for independent (standalone) vowels: अ आ इ ई … औ"""
    cp = ord(ch)
    return 0x0904 <= cp <= 0x0914


def is_vowel_mark(ch: str) -> bool:
    """True for dependent vowel signs (mātrās): ा ि ी ु ू … ौ"""
    cp = ord(ch)
    return (0x093E <= cp <= 0x094C) or cp == 0x093F


def is_short_vowel_mark(ch: str) -> bool:
    return ch in SHORT_VOWEL_MARKS


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 2 — SYLLABIFICATION
# ─────────────────────────────────────────────────────────────────────────────

def _parse_word(word: str) -> list[dict]:
    """
    Split a single Devanagari word into syllable dictionaries.

    Each dict has:
        'text'          : str   — the Unicode characters of this syllable
        'vowel_length'  : str   — 'short' | 'long' | 'anusvara' | 'visarga' | 'none'
        'heavy_position': bool  — set later; True = short vowel made guru by conjunct
    """
    chars  = list(word)
    n      = len(chars)
    syls   = []
    i      = 0

    while i < n:
        ch = chars[i]

        # ── skip non-Devanagari characters (punctuation, digits, etc.) ──
        if not (is_consonant(ch) or is_independent_vowel(ch)):
            i += 1
            continue

        syl = {'text': '', 'vowel_length': 'short', 'heavy_position': False}

        # ── CASE A: standalone independent vowel (अ, आ, इ …) ──
        if is_independent_vowel(ch):
            syl['text']         = ch
            syl['vowel_length'] = 'short' if ch in SHORT_INDEPENDENT_VOWELS else 'long'
            i += 1
            # absorb anusvara / chandrabindu / visarga that follows immediately
            if i < n and chars[i] in (ANUSVARA, CHANDRABINDU):
                syl['text']        += chars[i]
                syl['vowel_length'] = 'anusvara'
                i += 1
            elif i < n and chars[i] == VISARGA:
                syl['text']        += chars[i]
                syl['vowel_length'] = 'visarga'
                i += 1
            syls.append(syl)
            continue

        # ── CASE B: consonant onset (possibly a conjunct cluster) ──
        syl['text'] += ch
        i += 1

        # optional nukta on the first consonant
        if i < n and chars[i] == NUKTA:
            syl['text'] += chars[i]
            i += 1

        # absorb halant + following consonant (conjunct formation)
        while i < n and chars[i] == HALANT:
            if i + 1 < n and is_consonant(chars[i + 1]):
                syl['text'] += chars[i]       # halant
                syl['text'] += chars[i + 1]   # next consonant
                i += 2
                if i < n and chars[i] == NUKTA:
                    syl['text'] += chars[i]
                    i += 1
            else:
                # halant without a following consonant → this consonant has no
                # vowel and acts as a coda to the PREVIOUS syllable
                syl['text'] += chars[i]
                i += 1
                syl['vowel_length'] = 'none'
                break

        if syl['vowel_length'] == 'none':
            # Pure coda consonant — attach to previous syllable and mark it heavy
            if syls:
                syls[-1]['text'] += syl['text']
                if syls[-1]['vowel_length'] == 'short':
                    syls[-1]['heavy_position'] = True
            continue

        # ── determine the nucleus vowel ──
        if i < n and is_vowel_mark(chars[i]):
            vm = chars[i]
            syl['text']        += vm
            syl['vowel_length'] = 'short' if is_short_vowel_mark(vm) else 'long'
            i += 1
        elif i < n and chars[i] == HALANT:
            # explicit halant after the vowel-mark stage → no vowel
            syl['text']        += chars[i]
            syl['vowel_length'] = 'none'
            i += 1
            if syls:
                syls[-1]['text'] += syl['text']
                if syls[-1]['vowel_length'] == 'short':
                    syls[-1]['heavy_position'] = True
            continue
        else:
            # inherent short 'a' (अ) vowel
            syl['vowel_length'] = 'short'

        # absorb anusvara / chandrabindu / visarga after the vowel
        if i < n and chars[i] in (ANUSVARA, CHANDRABINDU):
            syl['text']        += chars[i]
            syl['vowel_length'] = 'anusvara'
            i += 1
        elif i < n and chars[i] == VISARGA:
            syl['text']        += chars[i]
            syl['vowel_length'] = 'visarga'
            i += 1

        syls.append(syl)

    return syls


def syllabify_line(text: str) -> list[dict]:
    """
    Tokenise a full line of Devanagari text into syllables, then apply the
    heavy-by-position (sanyog guru) rule across word boundaries.
    """
    all_syls = []
    for word in text.split():
        all_syls.extend(_parse_word(word))

    # ── heavy-by-position rule ──
    # A short-vowel syllable is upgraded to GURU when the NEXT syllable
    # begins with a conjunct consonant cluster (i.e. its text contains a halant
    # before the vowel mark).
    for i in range(len(all_syls) - 1):
        s  = all_syls[i]
        ns = all_syls[i + 1]
        if s['vowel_length'] == 'short' and not s['heavy_position']:
            if HALANT in ns['text']:   # next syllable has conjunct onset
                s['heavy_position'] = True

    return all_syls


def get_weight(syl: dict) -> str:
    """Return 'G' (guru / heavy) or 'L' (laghu / light)."""
    if syl['vowel_length'] in ('long', 'anusvara', 'visarga') or syl['heavy_position']:
        return 'G'
    return 'L'


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 3 — SAVAIYA PATTERN DEFINITIONS
# ─────────────────────────────────────────────────────────────────────────────
# Each Savaiya type is defined by the sequence of G (guru) and L (laghu)
# syllables expected in every pada (line).
#
# The eight classical ganas:
#   यगण Ya  = L G G  (1 2 2)
#   मगण Ma  = G G G  (2 2 2)
#   तगण Ta  = G G L  (2 2 1)
#   रगण Ra  = G L G  (2 1 2)
#   जगण Ja  = L G L  (1 2 1)
#   भगण Bha = G L L  (2 1 1)
#   नगण Na  = L L L  (1 1 1)
#   सगण Sa  = L L G  (1 1 2)
#
# Source: user-provided canonical list, verified against classical prosody texts.
# ─────────────────────────────────────────────────────────────────────────────

# Shorthand gana sequences for readability
_BHA = ['G','L','L']   # भगण  2 1 1
_JA  = ['L','G','L']   # जगण  1 2 1
_SA  = ['L','L','G']   # सगण  1 1 2
_RA  = ['G','L','G']   # रगण  2 1 2
_YA  = ['L','G','G']   # यगण  1 2 2
_L   = ['L']           # एकल लघु
_G   = ['G']           # एकल गुरु

SAVAIYA_TYPES: dict[str, dict] = {

    # ── 22-syllable ──────────────────────────────────────────────────────────
    '1. मदिरा  (Madirā)  — 22 वर्ण': {
        'gana_desc' : '7 × भगण (2 1 1)  +  गुरु (2)',
        'total'     : 22,
        'pattern'   : _BHA * 7 + _G,
        'gana_name' : 'भगण (Bha-gaṇa)',
        'schema'    : '(211) × 7 + 2',
    },

    # ── 23-syllable ──────────────────────────────────────────────────────────
    '2. मत्तगयंद  (Mattagayanda)  — 23 वर्ण': {
        'gana_desc' : '7 × भगण (2 1 1)  +  गुरु गुरु (2 2)',
        'total'     : 23,
        'pattern'   : _BHA * 7 + _G + _G,
        'gana_name' : 'भगण (Bha-gaṇa)',
        'schema'    : '(211) × 7 + 2 2',
    },

    '3. सुमुखी  (Sumukhī)  — 23 वर्ण': {
        'gana_desc' : '7 × जगण (1 2 1)  +  लघु (1)  +  गुरु (2)',
        'total'     : 23,
        'pattern'   : _JA * 7 + _L + _G,
        'gana_name' : 'जगण (Ja-gaṇa)',
        'schema'    : '(121) × 7 + 1 + 2',
    },

    # ── 24-syllable ──────────────────────────────────────────────────────────
    '4. किरीट  (Kirīṭa)  — 24 वर्ण': {
        'gana_desc' : '8 × भगण (2 1 1)',
        'total'     : 24,
        'pattern'   : _BHA * 8,
        'gana_name' : 'भगण (Bha-gaṇa)',
        'schema'    : '(211) × 8',
    },

    '5. गंगोदक  (Gaṅgodaka)  — 24 वर्ण': {
        'gana_desc' : '8 × रगण (2 1 2)',
        'total'     : 24,
        'pattern'   : _RA * 8,
        'gana_name' : 'रगण (Ra-gaṇa)',
        'schema'    : '(212) × 8',
    },

    '6. मुक्तहरा  (Muktaharā)  — 24 वर्ण': {
        'gana_desc' : '8 × जगण (1 2 1)',
        'total'     : 24,
        'pattern'   : _JA * 8,
        'gana_name' : 'जगण (Ja-gaṇa)',
        'schema'    : '(121) × 8',
    },

    '7. वाम  (Vāma)  — 24 वर्ण': {
        'gana_desc' : '7 × जगण (1 2 1)  +  यगण (1 2 2)',
        'total'     : 24,
        'pattern'   : _JA * 7 + _YA,
        'gana_name' : 'जगण + यगण  (Ja + Ya)',
        'schema'    : '(121) × 7 + (122)',
    },

    '8. अरसात  (Arasāta)  — 24 वर्ण': {
        'gana_desc' : '7 × भगण (2 1 1)  +  रगण (2 1 2)',
        'total'     : 24,
        'pattern'   : _BHA * 7 + _RA,
        'gana_name' : 'भगण + रगण  (Bha + Ra)',
        'schema'    : '(211) × 7 + (212)',
    },

    '9. दुर्मिल  (Durmila)  — 24 वर्ण': {
        'gana_desc' : '8 × सगण (1 1 2)',
        'total'     : 24,
        'pattern'   : _SA * 8,
        'gana_name' : 'सगण (Sa-gaṇa)',
        'schema'    : '(112) × 8',
    },

    '10. महाभुजंगप्रयात  (Mahābhujaṅgaprayāta)  — 24 वर्ण': {
        'gana_desc' : '8 × यगण (1 2 2)',
        'total'     : 24,
        'pattern'   : _YA * 8,
        'gana_name' : 'यगण (Ya-gaṇa)',
        'schema'    : '(122) × 8',
    },

    # ── 25-syllable ──────────────────────────────────────────────────────────
    '11. अरविंद  (Aravinda)  — 25 वर्ण': {
        'gana_desc' : '8 × सगण (1 1 2)  +  लघु (1)',
        'total'     : 25,
        'pattern'   : _SA * 8 + _L,
        'gana_name' : 'सगण (Sa-gaṇa)',
        'schema'    : '(112) × 8 + 1',
    },

    '12. सुंदरी  (Sundarī)  — 25 वर्ण': {
        'gana_desc' : '8 × सगण (1 1 2)  +  गुरु (2)',
        'total'     : 25,
        'pattern'   : _SA * 8 + _G,
        'gana_name' : 'सगण (Sa-gaṇa)',
        'schema'    : '(112) × 8 + 2',
    },

    # ── 26-syllable ──────────────────────────────────────────────────────────
    '13. सुख  (Sukha)  — 26 वर्ण': {
        'gana_desc' : '8 × सगण (1 1 2)  +  लघु (1)  +  गुरु (2)',
        'total'     : 26,
        'pattern'   : _SA * 8 + _L + _G,
        'gana_name' : 'सगण (Sa-gaṇa)',
        'schema'    : '(112) × 8 + 1 + 2',
    },

    '14. सुखी  (Sukhī)  — 26 वर्ण': {
        'gana_desc' : '8 × सगण (1 1 2)  +  लघु (1)  +  लघु (1)',
        'total'     : 26,
        'pattern'   : _SA * 8 + _L + _L,
        'gana_name' : 'सगण (Sa-gaṇa)',
        'schema'    : '(112) × 8 + 1 + 1',
    },
}


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 4 — HTML RENDERING HELPERS
# ─────────────────────────────────────────────────────────────────────────────

def render_syllable_row(syllables: list[dict], weights: list[str],
                         pattern: list[str]) -> str:
    """
    Build an HTML snippet showing each syllable of the line, colour-coded:
        • Green  → correct weight
        • Red    → wrong weight (meter broken)
        • Red    → extra syllables (beyond expected count)
    """
    html = (
        '<div style="display:flex; flex-wrap:wrap; gap:4px 2px; '
        'align-items:flex-end; margin:10px 0 4px 0;">'
    )
    for idx, syl in enumerate(syllables):
        w    = weights[idx]
        text = syl['text']
        num  = '2' if w == 'G' else '1'

        if idx < len(pattern) and w == pattern[idx]:
            # ── correct ──
            html += (
                f'<div style="display:inline-flex; flex-direction:column; '
                f'align-items:center; margin:0 3px;">'
                f'<span style="font-size:1.45em; font-family:serif; '
                f'color:#1a5c38; font-weight:600; '
                f'padding:2px 5px; border-radius:4px;">{text}</span>'
                f'<span style="font-size:0.72em; color:#4ade80; '
                f'font-family:monospace; font-weight:700;">{num}</span>'
                f'</div>'
            )
        else:
            # ── error (wrong weight OR extra syllable) ──
            html += (
                f'<div style="display:inline-flex; flex-direction:column; '
                f'align-items:center; margin:0 3px;">'
                f'<span style="font-size:1.45em; font-family:serif; '
                f'color:#b91c1c; font-weight:700; '
                f'background:#fee2e2; padding:2px 5px; border-radius:4px; '
                f'box-shadow:0 0 0 1.5px #fca5a5;">{text}</span>'
                f'<span style="font-size:0.72em; color:#ef4444; '
                f'font-family:monospace; font-weight:700;">{num}</span>'
                f'</div>'
            )
    html += '</div>'
    return html


def render_weight_comparison(weights: list[str], pattern: list[str]) -> str:
    """Render two rows: actual vs expected, colour-highlighting mismatches."""
    actual_nums   = ['2' if w == 'G' else '1' for w in weights]
    expected_nums = ['2' if p == 'G' else '1' for p in pattern]

    # pad shorter list for alignment
    max_len = max(len(actual_nums), len(expected_nums))
    actual_nums   += ['?'] * (max_len - len(actual_nums))
    expected_nums += ['—'] * (max_len - len(expected_nums))

    def cell(num, is_err, is_exp=False):
        if is_exp:
            return (f'<span style="display:inline-block;width:18px;'
                    f'text-align:center;color:#94a3b8;font-family:monospace;">{num}</span>')
        color = '#ef4444' if is_err else '#4ade80'
        return (f'<span style="display:inline-block;width:18px;'
                f'text-align:center;color:{color};font-family:monospace;'
                f'font-weight:{"700" if is_err else "400"};">{num}</span>')

    actual_cells   = ''
    expected_cells = ''
    for a, e in zip(actual_nums, expected_nums):
        err = (a != e)
        actual_cells   += cell(a, err)
        expected_cells += cell(e, False, is_exp=True)

    html = (
        '<div style="background:#0f1f14; border-radius:6px; padding:8px 12px; '
        'margin:4px 0; font-size:0.85em; line-height:2;">'
        f'<div><span style="color:#6b7280;width:90px;display:inline-block;">वास्तविक:</span> {actual_cells}</div>'
        f'<div><span style="color:#6b7280;width:90px;display:inline-block;">अपेक्षित:</span> {expected_cells}</div>'
        '</div>'
    )
    return html


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 5 — STREAMLIT PAGE LAYOUT & UI
# ─────────────────────────────────────────────────────────────────────────────

st.set_page_config(
    page_title='सवैया छंद जाँचक',
    page_icon='📜',
    layout='wide',
    initial_sidebar_state='collapsed',
)

# ── global CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
  @import url('https://fonts.googleapis.com/css2?family=Tiro+Devanagari+Hindi:ital@0;1&family=EB+Garamond:ital,wght@0,400;0,600;1,400&display=swap');

  html, body, [class*="css"] {
      font-family: 'EB Garamond', Georgia, serif;
      background-color: #0a1510;
      color: #d4c9a8;
  }

  /* header strip */
  .header-strip {
      background: linear-gradient(135deg, #1a3a24 0%, #0f2318 60%, #162b1e 100%);
      border: 1px solid #2d5a3d;
      border-radius: 12px;
      padding: 28px 36px 22px;
      margin-bottom: 28px;
      box-shadow: 0 4px 24px rgba(0,0,0,0.5);
  }
  .header-strip h1 {
      font-size: 2.6em;
      font-family: 'Tiro Devanagari Hindi', serif;
      color: #e8d5a3;
      margin: 0 0 4px 0;
      letter-spacing: 0.02em;
  }
  .header-strip .subtitle {
      color: #86b896;
      font-size: 1.05em;
      font-style: italic;
  }

  /* settings card */
  .settings-card {
      background: #111e17;
      border: 1px solid #2a4a34;
      border-radius: 10px;
      padding: 20px 22px;
      margin-bottom: 16px;
  }

  /* result card */
  .result-card {
      background: #0d1a12;
      border: 1px solid #264535;
      border-radius: 10px;
      padding: 18px 22px 14px;
      margin-bottom: 18px;
  }
  .result-card .line-label {
      font-size: 0.78em;
      text-transform: uppercase;
      letter-spacing: 0.12em;
      color: #5a8f6a;
      margin-bottom: 2px;
  }

  /* note boxes */
  .note-warn {
      background: #1f1500;
      border-left: 3px solid #d97706;
      border-radius: 0 6px 6px 0;
      padding: 9px 14px;
      margin: 8px 0;
      font-size: 0.92em;
      color: #fbbf24;
  }
  .note-ok {
      background: #071510;
      border-left: 3px solid #16a34a;
      border-radius: 0 6px 6px 0;
      padding: 9px 14px;
      margin: 8px 0;
      font-size: 0.92em;
      color: #4ade80;
  }
  .note-info {
      background: #0a1820;
      border-left: 3px solid #3b82f6;
      border-radius: 0 6px 6px 0;
      padding: 9px 14px;
      margin: 8px 0;
      font-size: 0.92em;
      color: #93c5fd;
  }

  /* gana guide chip */
  .gana-chip {
      display:inline-block; background:#1a3329; border:1px solid #2d5a3d;
      border-radius:5px; padding:3px 10px; margin:3px 3px 3px 0;
      font-size:0.82em; font-family: 'EB Garamond', serif; color:#a7d4b4;
  }

  /* pattern display */
  .pattern-box {
      background:#131f18; border:1px solid #224430; border-radius:8px;
      padding:10px 14px; margin:10px 0 4px;
      font-family:monospace; font-size:0.85em; color:#7ec89a;
      line-height:1.8;
  }

  /* Streamlit overrides */
  .stButton > button {
      background: linear-gradient(135deg, #1a5c38, #0f3d24) !important;
      color: #e8d5a3 !important;
      border: 1px solid #2d7a4a !important;
      border-radius: 8px !important;
      font-size: 1.1em !important;
      padding: 10px 28px !important;
      font-family: 'EB Garamond', serif !important;
      letter-spacing: 0.05em;
  }
  .stButton > button:hover {
      background: linear-gradient(135deg, #226b44, #145530) !important;
      box-shadow: 0 0 12px rgba(74,222,128,0.15) !important;
  }

  .stTextInput > div > div > input {
      background: #0d1a12 !important;
      border: 1px solid #2a4a34 !important;
      color: #e8d5a3 !important;
      font-family: 'Tiro Devanagari Hindi', serif !important;
      font-size: 1.2em !important;
      border-radius: 6px !important;
  }
  .stTextInput > div > div > input:focus {
      border-color: #4ade80 !important;
      box-shadow: 0 0 0 2px rgba(74,222,128,0.12) !important;
  }
  .stTextInput label {
      color: #7ec89a !important;
      font-family: 'EB Garamond', serif !important;
  }

  .stSelectbox > div > div {
      background: #0d1a12 !important;
      border: 1px solid #2a4a34 !important;
      color: #e8d5a3 !important;
      border-radius: 6px !important;
  }
  .stSelectbox label { color: #7ec89a !important; }

  hr { border-color: #1e3828 !important; }
  h3, h4 { color: #b8d4c4 !important; }
</style>
""", unsafe_allow_html=True)

# ── HEADER ────────────────────────────────────────────────────────────────────
st.markdown("""
<div class="header-strip">
  <h1>📜 सवैया छंद जाँचक</h1>
  <div class="subtitle">Savaiya Meter Checker &nbsp;·&nbsp; वर्णिक छंद विश्लेषण</div>
</div>
""", unsafe_allow_html=True)

# ── MAIN LAYOUT ───────────────────────────────────────────────────────────────
left_col, right_col = st.columns([1, 1.8], gap='large')

# ─── LEFT COLUMN: Settings + guide ───────────────────────────────────────────
with left_col:
    st.markdown('<div class="settings-card">', unsafe_allow_html=True)
    st.markdown("#### सवैया प्रकार चुनें")

    savaiya_choice = st.selectbox(
        'Savaiya Type:',
        list(SAVAIYA_TYPES.keys()),
        label_visibility='collapsed',
    )
    info    = SAVAIYA_TYPES[savaiya_choice]
    pattern = info['pattern']

    st.markdown(
        f'<div class="note-info" style="margin-top:10px;">'
        f'<b>{info["gana_name"]}</b><br>'
        f'{info["gana_desc"]}<br>'
        f'<span style="font-family:monospace; font-size:0.9em; color:#93c5fd;">'
        f'संकेत: {info["schema"]}</span><br>'
        f'<span style="opacity:0.8;">({info["total"]} varnas per line)</span>'
        f'</div>',
        unsafe_allow_html=True,
    )
    st.markdown('</div>', unsafe_allow_html=True)

    # ── Gana reference guide ──
    st.markdown('<div class="settings-card">', unsafe_allow_html=True)
    st.markdown("#### गण परिचय  *(Gana Reference)*")
    ganas = [
        ('यगण Ya', 'L G G', '1 2 2'),
        ('मगण Ma', 'G G G', '2 2 2'),
        ('तगण Ta', 'G G L', '2 2 1'),
        ('रगण Ra', 'G L G', '2 1 2'),
        ('जगण Ja', 'L G L', '1 2 1'),
        ('भगण Bha','G L L', '2 1 1'),
        ('नगण Na', 'L L L', '1 1 1'),
        ('सगण Sa', 'L L G', '1 1 2'),
    ]
    chips = ''
    for name, glg, nums in ganas:
        chips += f'<div class="gana-chip"><b>{name}</b> = {nums}</div>'
    st.markdown(chips, unsafe_allow_html=True)

    st.markdown(
        '<div style="margin-top:12px;font-size:0.85em;color:#7ec89a;">'
        '<b>L = लघु (1)</b> — short vowel, not followed by conjunct<br>'
        '<b>G = गुरु (2)</b> — long vowel / anusvara / visarga / sanyog'
        '</div>',
        unsafe_allow_html=True,
    )
    st.markdown('</div>', unsafe_allow_html=True)

# ─── RIGHT COLUMN: Input + Analysis ──────────────────────────────────────────
with right_col:
    st.markdown("#### पद्य दर्ज करें  *(Enter Verse — 1 to 4 lines)*")

    raw_lines = []
    for i in range(1, 5):
        val = st.text_input(
            f'पंक्ति {i} / Line {i}:',
            key=f'line_{i}',
            placeholder='यहाँ देवनागरी में लिखें …',
        )
        if val.strip():
            raw_lines.append(val.strip())

    analyse = st.button('🔍  जाँचें  ( Analyse )', use_container_width=True)

# ─── ANALYSIS OUTPUT ─────────────────────────────────────────────────────────
if analyse:
    if not raw_lines:
        st.warning('कृपया कम से कम एक पंक्ति दर्ज करें।  Please enter at least one line.')
    else:
        st.markdown('---')
        st.markdown('### विश्लेषण परिणाम  *(Metrical Analysis)*')

        overall_ok = True

        for ln_idx, line in enumerate(raw_lines, 1):
            syllables   = syllabify_line(line)
            weights     = [get_weight(s) for s in syllables]
            actual_count = len(syllables)
            expected_count = len(pattern)

            st.markdown(f'<div class="result-card">', unsafe_allow_html=True)
            st.markdown(f'<div class="line-label">पंक्ति {ln_idx}  /  Line {ln_idx}</div>', unsafe_allow_html=True)

            # ── original line text ──
            st.markdown(
                f'<div style="font-size:1.5em; font-family:\'Tiro Devanagari Hindi\',serif; '
                f'color:#e8d5a3; margin-bottom:6px; line-height:1.6;">{line}</div>',
                unsafe_allow_html=True,
            )

            # ── syllable row with colour-coded weights below ──
            st.markdown(render_syllable_row(syllables, weights, pattern), unsafe_allow_html=True)

            # ── numeric comparison ──
            st.markdown(render_weight_comparison(weights, pattern), unsafe_allow_html=True)

            # ── collect notes ──
            error_syls = [
                (idx + 1, syl['text'], pattern[idx], weights[idx])
                for idx, syl in enumerate(syllables)
                if idx < len(pattern) and weights[idx] != pattern[idx]
            ]
            extra_syls = syllables[len(pattern):]  # syllables beyond expected count

            notes_html = ''

            # — wrong-weight notes —
            if error_syls:
                overall_ok = False
                for pos, text, exp, got in error_syls:
                    exp_label = 'गुरु G (2)' if exp == 'G' else 'लघु L (1)'
                    got_label = 'गुरु G (2)' if got == 'G' else 'लघु L (1)'
                    notes_html += (
                        f'<div class="note-warn">'
                        f'⚠️ <b>वर्ण {pos} — "{text}":</b> '
                        f'यहाँ <b>{exp_label}</b> चाहिए, पर यह <b>{got_label}</b> है।&nbsp;'
                        f'<span style="opacity:0.75;">'
                        f'(Position {pos} "{text}" should be {exp_label} but is {got_label} — laya is broken here.)'
                        f'</span>'
                        f'</div>'
                    )

            # — syllable count notes —
            diff = actual_count - expected_count
            if diff > 0:
                overall_ok = False
                notes_html += (
                    f'<div class="note-warn">'
                    f'⚠️ इस पंक्ति में <b>{diff} अतिरिक्त वर्ण</b> हैं '
                    f'({actual_count} वर्ण हैं, {expected_count} चाहिए)।&nbsp;'
                    f'<span style="opacity:0.75;">'
                    f'(Line has {diff} extra syllable(s): {actual_count} found, {expected_count} expected.)'
                    f'</span>'
                    f'</div>'
                )
            elif diff < 0:
                overall_ok = False
                notes_html += (
                    f'<div class="note-warn">'
                    f'⚠️ इस पंक्ति में <b>{abs(diff)} वर्ण कम</b> हैं '
                    f'({actual_count} वर्ण हैं, {expected_count} चाहिए)।&nbsp;'
                    f'<span style="opacity:0.75;">'
                    f'(Line is {abs(diff)} syllable(s) short: {actual_count} found, {expected_count} expected.)'
                    f'</span>'
                    f'</div>'
                )

            if not error_syls and diff == 0:
                notes_html += (
                    '<div class="note-ok">'
                    '✅ यह पंक्ति छंद के अनुसार बिल्कुल सही है!&nbsp;'
                    '<span style="opacity:0.75;">(This line is perfectly in meter.)</span>'
                    '</div>'
                )

            if notes_html:
                st.markdown(notes_html, unsafe_allow_html=True)

            st.markdown('</div>', unsafe_allow_html=True)

        # ── auto-detect best matching type ──
        best_type = None
        best_score = -1
        all_line_weights = []
        for ln in raw_lines:
            s = syllabify_line(ln)
            all_line_weights.append([get_weight(x) for x in s])
        for type_name, type_info in SAVAIYA_TYPES.items():
            p = type_info['pattern']
            total_matches = 0
            total_possible = 0
            for ws in all_line_weights:
                compare_len = min(len(ws), len(p))
                total_possible += max(len(ws), len(p))
                for a, e in zip(ws[:compare_len], p[:compare_len]):
                    if a == e:
                        total_matches += 1
            score = total_matches / max(total_possible, 1)
            if score > best_score:
                best_score = score
                best_type = type_name
        if best_type and best_type != savaiya_choice:
            match_pct = int(best_score * 100)
            st.markdown(
                f'<div class="note-info" style="margin:10px 0;">'
                f'💡 <b>Auto-detect:</b> Your verse matches <b>{match_pct}%</b> of '
                f'<b>{best_type.split("—")[0].strip()}</b>. '
                f'Try selecting it from the dropdown above for a closer check.'
                f'</div>',
                unsafe_allow_html=True,
            )

        # ── overall verdict ──
        if len(raw_lines) == 4:
            if overall_ok:
                st.markdown(
                    '<div class="note-ok" style="font-size:1.05em;padding:14px 18px;">'
                    '🎉 <b>सम्पूर्ण सवैया छंद में है!</b>&nbsp;'
                    'All four lines follow the chosen Savaiya pattern perfectly.'
                    '</div>',
                    unsafe_allow_html=True,
                )
            else:
                st.markdown(
                    '<div class="note-warn" style="font-size:1.05em;padding:14px 18px;">'
                    '✍️ <b>पद्य में सुधार की आवश्यकता है।</b>&nbsp;'
                    'The verse needs correction — see the notes above.'
                    '</div>',
                    unsafe_allow_html=True,
                )

# ── FOOTER ───────────────────────────────────────────────────────────────────
st.markdown('---')
st.markdown(
    '<div style="text-align:center;color:#3a6b4a;font-size:0.82em;'
    'font-style:italic;padding:8px 0;">'
    'सवैया छंद जाँचक &nbsp;·&nbsp; वर्णिक छंद विश्लेषण उपकरण<br>'
    'Syllabification follows standard Devanagari rules. '
    'Edge cases (rare conjuncts, borrowed words) may need manual review.'
    '</div>',
    unsafe_allow_html=True,
)
