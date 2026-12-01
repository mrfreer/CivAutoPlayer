"""Tiny OCR for Civilization's status-panel font.

Text in the left panel is black on a grey stipple. A line is cut into glyphs
at blank columns; each glyph's bitmap is looked up in glyphs.json. Unknown
glyphs come back as '?', and are saved to unknown_glyphs.json so they can be
labelled later with ocr.teach().
"""
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if getattr(sys, "frozen", False):
    # Packaged .exe: the bundled glyphs are read-only, so keep a writable
    # copy (which grows as the bot learns letters) in %LOCALAPPDATA%.
    DATA_DIR = os.path.join(os.environ.get("LOCALAPPDATA", HERE), "CivAutoPlayer")
    os.makedirs(DATA_DIR, exist_ok=True)
    if not os.path.exists(os.path.join(DATA_DIR, "glyphs.json")):
        shutil.copy(os.path.join(sys._MEIPASS, "glyphs.json"), DATA_DIR)
else:
    DATA_DIR = HERE
GLYPH_FILE = os.path.join(DATA_DIR, "glyphs.json")
UNKNOWN_FILE = os.path.join(DATA_DIR, "unknown_glyphs.json")

INK = (0, 0, 0)
LINE_H = 8

_glyphs = {}
_unknown = {}


def _load():
    global _glyphs, _unknown
    if os.path.exists(GLYPH_FILE):
        with open(GLYPH_FILE) as f:
            _glyphs = json.load(f)
    if getattr(sys, "frozen", False):
        # Letters shipped with a newer version of the app: add any missing.
        with open(os.path.join(sys._MEIPASS, "glyphs.json")) as f:
            for k, v in json.load(f).items():
                _glyphs.setdefault(k, v)
    if os.path.exists(UNKNOWN_FILE):
        with open(UNKNOWN_FILE) as f:
            _unknown = json.load(f)


_load()


def save_glyphs():
    with open(GLYPH_FILE, "w") as f:
        json.dump(_glyphs, f, indent=0, sort_keys=True)


def segment(px, x0, x1, y0, h=LINE_H, ink=INK):
    """Split one text line into [(x_start, key)] glyphs plus spaces (key None)."""
    cols = []
    for x in range(x0, x1):
        m = 0
        for dy in range(h):
            if px[x, y0 + dy] == ink:
                m |= 1 << dy
        cols.append(m)
    out, cur, start, gap = [], [], 0, 0
    for i, m in enumerate(cols):
        if m:
            if not cur:
                if out and gap >= 3:
                    out.append((x0 + i, None))
                start = i
            cur.append(m)
            gap = 0
        else:
            if cur:
                out.append((x0 + start, ",".join(map(str, cur))))
                cur = []
            gap += 1
    if cur:
        out.append((x0 + start, ",".join(map(str, cur))))
    return out


def read_chars(px, x0, x1, y0, h=LINE_H, ink=INK, learn=True, font=""):
    """Like read_line, but returns [(char, glyph_key)] (key None for spaces).

    `font` keeps glyphs of a different typeface (e.g. the Civilopedia's
    larger text) separate from the default panel font.
    """
    out = []
    for _, key in segment(px, x0, x1, y0, h, ink):
        if key is not None and font:
            key = font + ":" + key
        if key is None:
            out.append((" ", None))
        elif key in _glyphs:
            out.append((_glyphs[key], key))
        else:
            out.append(("?", key))
            if learn and key not in _unknown:
                _unknown[key] = ""
                with open(UNKNOWN_FILE, "w") as f:
                    json.dump(_unknown, f, indent=0)
    return out


def read_line(px, x0, x1, y0, h=LINE_H, ink=INK, learn=True, font=""):
    return "".join(c for c, _ in read_chars(px, x0, x1, y0, h, ink, learn,
                                            font)).strip()


def resolve(raw, vocab):
    """Match OCR text containing '?' wildcards to exactly one vocab word.

    Leading junk (stray map pixels read as glyphs) is tolerated: the longest
    suffix of `raw` that matches wins. Returns (word, offset_in_raw) or None.
    """
    for k in range(len(raw)):
        cand = raw[k:]
        if not cand or cand[0] == " ":
            continue
        if cand in vocab:
            return cand, k
        known = sum(ch not in "? " for ch in cand)
        # Mostly-unreadable text matches far too much; insist that at least
        # half the letters are actually recognised.
        if "?" in cand and known >= max(3, (len(cand) + 1) // 2):
            hits = [w for w in vocab if len(w) == len(cand) and
                    all(a == "?" or a == b for a, b in zip(cand, w))]
            if len(hits) == 1:
                return hits[0], k
    return None


def learn_from(chars, truth):
    """Label the unknown glyphs in `chars` using the known `truth` string."""
    if len(chars) != len(truth):
        return False
    changed = False
    for (c, key), t in zip(chars, truth):
        if c == "?" and key and t not in " ?":
            _glyphs[key] = t
            _unknown.pop(key, None)
            changed = True
    if changed:
        save_glyphs()
    return changed


def teach(px, x0, x1, y0, truth, h=LINE_H, ink=INK, font=""):
    """Label glyphs on a line whose text is known. Returns True on success."""
    segs = [(font + ":" + k if k and font else k)
            for _, k in segment(px, x0, x1, y0, h, ink)]
    chars = list(truth)
    if len(segs) != len(chars):
        return False
    for key, ch in zip(segs, chars):
        if key is None:
            if ch != " ":
                return False
        else:
            _glyphs[key] = ch
            _unknown.pop(key, None)
    return True


def render(key):
    cols = [int(c) for c in key.split(",")]
    return "\n".join("".join("#" if c >> r & 1 else "." for c in cols)
                     for r in range(LINE_H))
