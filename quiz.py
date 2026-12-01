"""Answer Civilization's copy-protection quiz.

The quiz shows a picture of an advance and asks which two advances are
required to learn it. Every option listed is a real prerequisite pair, so
the bot has to recognise the picture. It does that with a library built
from the game's own Civilopedia (`python quiz.py --harvest`): for each
advance, the picture from its page and the "Requires X and Y" line.

Reference labels must also agree with the manual's illustrated quiz plates.
Electricity/Superconductor were reversed in the stored references and corrected
on 2026-11-25. See tests/fixtures/quiz-picture-audit.json; run test_quiz_live after
any re-harvest. Matching a reference to itself does not validate its label.
"""
import json
import os
import re
import sys
import time
from types import SimpleNamespace

import numpy as np
from PIL import Image

import ocr
from quiz_pages import PAGES

HERE = os.path.dirname(os.path.abspath(__file__))
if getattr(sys, "frozen", False):
    BUNDLE = sys._MEIPASS
else:
    BUNDLE = HERE
DATA_FILE = os.path.join(BUNDLE, "quiz_data.json")
PIC_DIR = os.path.join(BUNDLE, "quiz_pics")

BG = (235, 235, 235)                 # page / quiz background
PEDIA_INK = (48, 77, 178)            # blue "Requires ..." text

# The Civilopedia advance list, in its on-screen order (3 columns).
PEDIA_LIST = [
    ["Advanced Flight", "Alphabet", "Astronomy", "Atomic Theory", "Automobile",
     "Banking", "Bridge Building", "Bronze Working", "Ceremonial Burial",
     "Chemistry", "Chivalry", "Code of Laws", "Combustion", "Communism",
     "Computers", "Conscription", "Construction", "Currency", "Democracy",
     "Electricity", "Electronics", "Engineering", "Explosives", "Feudalism",
     "Flight", "Fusion Power"],
    ["Genetic Engineering", "Gunpowder", "Horseback Riding",
     "Industrialization", "Invention", "Iron Working", "Labor Union",
     "Literacy", "Magnetism", "Map Making", "Masonry", "Mass Production",
     "Mathematics", "Medicine", "Metallurgy", "Monarchy", "Mysticism",
     "Navigation", "Nuclear Fission", "Nuclear Power", "Philosophy",
     "Physics", "Plastics", "Pottery", "Railroad", "Recycling"],
    ["Refining", "Religion", "Robotics", "Rocketry", "Space Flight",
     "Steam Engine", "Steel", "Superconductor", "The Corporation",
     "The Republic", "The Wheel", "Theory of Gravity", "Trade", "University",
     "Writing"],
]
ALL_TECHS = [t for col in PEDIA_LIST for t in col]

# How the game spells some names in "Requires ..." text and quiz options.
SPELLINGS = {"SuperConductor": "Superconductor", "RailRoad": "Railroad",
             "MapMaking": "Map Making", "Genetic Engineeri.": "Genetic Engineering",
             "Genetic Eng": "Genetic Engineering"}
VOCAB = sorted(set(ALL_TECHS) | set(SPELLINGS))


def canon(name):
    return SPELLINGS.get(name, name)


# --- pictures ---------------------------------------------------------------

# Colours that are never part of a picture: page border red, menu
# highlight cyan, and the black text of the quiz answers.
IGNORE = [(247, 85, 85), (85, 255, 255), (12, 227, 235), (0, 0, 0)]


def crop_picture(img, box):
    """Cut the non-background picture out of `box` (x0, y0, x1, y1)."""
    if not isinstance(img, np.ndarray):
        img = np.asarray(img.convert("RGB").crop(box), dtype=np.int16)
    a = img.astype(np.int16).copy()
    for c in IGNORE:
        a[np.all(a == c, axis=2)] = BG
    mask = np.any(np.abs(a - np.array(BG)) > 12, axis=2)
    ys, xs = np.nonzero(mask)
    if len(xs) < 30:
        return None
    return a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def _aligned_similarity(p, q):
    """Fraction of matching pixels after aligning two crops at the top-left."""
    h, w = min(p.shape[0], q.shape[0]), min(p.shape[1], q.shape[1])
    if h < 8 or w < 8:
        return 0.0
    size_pen = (h * w) / max(p.shape[0] * p.shape[1], q.shape[0] * q.shape[1])
    best = 0.0
    # Allow a couple of pixels of offset between the two pictures.
    for dy in range(-2, 3):
        for dx in range(-2, 3):
            pa = p[max(dy, 0):h + min(dy, 0), max(dx, 0):w + min(dx, 0)]
            qa = q[max(-dy, 0):h + min(-dy, 0), max(-dx, 0):w + min(-dx, 0)]
            hh, ww = min(pa.shape[0], qa.shape[0]), min(pa.shape[1], qa.shape[1])
            same = np.all(np.abs(pa[:hh, :ww] - qa[:hh, :ww]) < 24, axis=2).mean()
            best = max(best, same)
    return best * size_pen


def similarity(p,q):
    """Account for the verified Civilopedia capture border without relaxing pixel agreement."""
    score=_aligned_similarity(p,q)
    # Recorded Medicine and Literacy pages include four header rows and two
    # footer rows outside the quiz artwork. Only try this known layout when
    # dimensions match; retain normal matching for clean reference images.
    if q.shape[0]==p.shape[0]+6 and abs(q.shape[1]-p.shape[1])<=2:
        score=max(score,_aligned_similarity(p,q[4:-2]))
    return score


# --- harvesting from the Civilopedia ----------------------------------------

PEDIA_PIC_BOX = (9, 10, 125, 72)     # picture area on an advance's page


def is_pedia_list(img):
    """The Civilopedia index: green title bar and a red EXIT at the top."""
    a = np.asarray(img.convert("RGB"))
    title = np.all(a[2:10, 62:258] == (97, 227, 101), axis=2).sum()
    exit_ = np.all(a[3:10, 285:312] == (247, 85, 85), axis=2).sum()
    return title > 300 and exit_ > 40


def wait_for(hwnd, test, timeout=4.0):
    import winio
    end = time.time() + timeout
    while time.time() < end:
        img = winio.capture(hwnd)
        if test(img):
            return img
        time.sleep(0.25)
    return None


def harvest(hwnd):
    """Walk every advance in the Civilopedia; save picture + prerequisites.

    Every step is checked (index showing / page showing) and the walk stops
    at the first surprise rather than clicking blindly.
    """
    import winio
    import civbot
    import menus
    os.makedirs(os.path.join(HERE, "quiz_pics"), exist_ok=True)
    data = {}
    if not winio.focus(hwnd):
        raise SystemExit("couldn't focus DOSBox")
    for _ in range(6):                      # clear any tips/popups first
        f = civbot.Frame(winio.capture(hwnd))
        if f.is_map_view() and not f.has_popup():
            break
        winio.key("space"); time.sleep(1.2)
    else:
        raise SystemExit("start from the game map")
    winio.key("c", mods=["alt"])                            # CIVILOPEDIA menu
    time.sleep(0.8)
    f = civbot.Frame(winio.capture(hwnd))
    if not menus.find_text(f, "Civilization Advances"):
        winio.key("esc")
        raise SystemExit("CIVILOPEDIA menu didn't open")
    winio.key("down"); time.sleep(0.2); winio.key("enter")
    if not wait_for(hwnd, is_pedia_list):
        raise SystemExit("advance list didn't open")

    def is_page(img):
        return civbot.Frame(img).is_bordered_page() and not is_pedia_list(img)

    for col, names in enumerate(PEDIA_LIST):
        for row, name in enumerate(names):
            winio.click(hwnd, 25 + 100 * col, 19 + 7 * row)
            page1 = wait_for(hwnd, is_page)
            if page1 is None:
                raise SystemExit(f"{name}: page didn't open")
            time.sleep(0.5)
            page1 = winio.capture(hwnd)
            pic = crop_picture(page1, PEDIA_PIC_BOX)
            if pic is not None:
                Image.fromarray(pic.astype(np.uint8)).save(
                    os.path.join(HERE, "quiz_pics", name + ".png"))
            winio.key("space"); time.sleep(1.0)
            page2 = winio.capture(hwnd)
            req = read_requires(page2.load())
            data[name] = req
            print(f"{name:22s} requires {req}", flush=True)
            winio.key("space")
            if not wait_for(hwnd, is_pedia_list):
                raise SystemExit(f"{name}: didn't return to the list")
            time.sleep(0.3)
    winio.click(hwnd, 298, 6, allow_menu_bar=True)          # EXIT
    with open(os.path.join(HERE, "quiz_data.json"), "w") as f:
        json.dump(data, f, indent=1)
    return data


def read_requires(px):
    """Find and parse 'Requires X and Y' on a Civilopedia page."""
    for y in range(60, 140):
        chars = ocr.read_chars(px, 20, 310, y, h=13, ink=PEDIA_INK,
                               learn=False, font="pedia")
        text = "".join(c for c, _ in chars)
        m = re.search(r"Requires (.+?)\s*$", text)
        if not m:
            continue
        found, pos = [], m.start(1)
        for part in m.group(1).split(" and "):
            idx = text.index(part, pos)
            pos = idx + len(part)
            hit = ocr.resolve(part.strip(), VOCAB)
            if hit:
                word, k = hit
                ocr.learn_from(chars[idx + k:idx + k + len(word)], word)
                found.append(canon(word))
            else:
                found.append(part.strip())
        return found
    return []


# --- answering --------------------------------------------------------------

_library = None


def library():
    global _library
    if _library is None:
        with open(DATA_FILE) as f:
            reqs = json.load(f)
        pics = {}
        for name in reqs:
            path = os.path.join(PIC_DIR, name + ".png")
            if os.path.exists(path):
                pics[name] = np.asarray(Image.open(path).convert("RGB"),
                                        dtype=np.int16)
        _library = (reqs, pics)
    return _library


QUIZ_PIC_BOX = (0, 80, 100, 175)     # the pictured advance, lower left


def identify(img):
    """Which advance is pictured on the quiz screen? -> (name, score)."""
    reqs, pics = library()
    pic = crop_picture(img, QUIZ_PIC_BOX)
    if pic is None:
        return None, 0.0
    scored = sorted(((similarity(pic, p), n) for n, p in pics.items()), reverse=True)
    return (scored[0][1], scored[0][0]) if scored else (None, 0.0)


def read_page_range(img):
    """Read a complete printed ten-page range; never guess missing digits."""
    import menus
    found = set()
    for _, chars, _ in menus.rows(SimpleNamespace(px=img.load()),
                                  x0=0, x1=150, y0=180, y1=198):
        # The long dash is absent from some learned glyph dictionaries. Only
        # recognize its exact five-column, one-pixel horizontal stroke here.
        text = ''.join('-' if key == '8,8,8,8,8' else ch for ch, key in chars)
        match = re.fullmatch(r'Pages\s+(\d{1,3})\s*-\s*(\d{1,3})', text.strip())
        if match:
            lo, hi = map(int, match.groups())
            if 1 <= lo <= 121 and lo % 10 == 1 and hi == lo + 9:
                found.add((lo, hi))
    return next(iter(found)) if len(found) == 1 else None


def assess(img, options):
    """Cross-check artwork, manual pages and offered prerequisite pairs.

    Scores are pixel similarity, not probabilities. A clearly leading picture
    may use the lower 0.50 floor only with an agreeing printed page range and
    a unique matching answer. Without a readable range retain the 0.60 floor.
    Never promote a runner-up because the leading picture's answer is absent.
    """
    reqs, pics = library()
    page_range = read_page_range(img)
    report = dict(policy='quiz_evidence_v1', accepted=False, answer=None,
                  technology=None, picture_score=0.0, page_range=page_range,
                  reason='picture_missing')
    pic = crop_picture(img, QUIZ_PIC_BOX)
    if pic is None or not pics:
        return report
    scored = sorted(((float(similarity(pic, p)), n) for n, p in pics.items()), reverse=True)
    score, tech = scored[0]
    runner_score, runner = scored[1] if len(scored) > 1 else (0.0, None)
    pairs = [frozenset(canon(p.strip()) for p in opt.split(' and ')) for opt in options]
    want = frozenset(canon(r) for r in reqs.get(tech, []))
    matches = [opt for opt, pair in zip(options, pairs) if len(want) == 2 and pair == want]
    page = PAGES.get(tech)
    candidates = [name for name, number in PAGES.items()
                  if page_range and page_range[0] <= number <= page_range[1]
                  and len(reqs.get(name, [])) == 2
                  and frozenset(canon(r) for r in reqs[name]) in pairs]
    report.update(technology=tech, picture_score=score, manual_page=page,
                  runner_up=runner, runner_up_score=runner_score,
                  picture_margin=score-runner_score, matching_answers=matches,
                  page_option_candidates=candidates)
    if page_range and (page is None or not page_range[0] <= page <= page_range[1]):
        report['reason'] = 'picture_page_conflict'
    elif len(matches) != 1:
        report['reason'] = 'answer_missing_or_ambiguous'
    elif score-runner_score < 0.10:
        report['reason'] = 'picture_ambiguous'
    elif score < (0.50 if page_range else 0.60):
        report['reason'] = 'picture_too_weak'
    else:
        report.update(accepted=True, answer=matches[0],
                      reason='picture_page_and_answer_agree' if page_range else 'picture_and_answer_agree')
    return report


def answer(img, options):
    """Compatibility tuple; use assess() for the complete decision evidence."""
    report = assess(img, options)
    return report['answer'], report['technology'], report['picture_score']


def read_options(frame):
    """Read every answer row, including the bottom of the full-screen quiz."""
    import menus
    options = []
    for y, chars, text in menus.rows(frame, x0=104, x1=318, y0=90, y1=184):
        m = re.search(r"([A-Za-z?. ]+?) and ([A-Za-z?. ]+)", text)
        if not m:
            continue
        a = ocr.resolve(m.group(1).strip(), VOCAB)
        b = ocr.resolve(m.group(2).strip(), VOCAB)
        if a and b and not any(abs(y - oy) < 6 for _, oy in options):
            options.append((f"{canon(a[0])} and {canon(b[0])}", y))
    return options


def highlighted_option(frame, options):
    import production
    return production.highlighted_item(frame, [(name,y,110) for name,y in options],
                                       bounds=(104,90,310,184))


def result(frame):
    """Explicit game verdict; a disappearing question alone proves nothing."""
    import menus
    blue=' '.join(text for _,_,text in menus.rows(frame,x0=40,y0=15,y1=50,ink=(121,142,255)))
    if 'Congratulations, you have proven your' in blue and 'worthiness.' in blue:
        return 'correct'
    red=' '.join(text for _,_,text in menus.rows(frame,x0=40,y0=20,y1=50,ink=(247,85,85)))
    if ('Word of your lack of knowledge spreads' in red and
            'realm soldiers return to their homes.' in red):
        return 'incorrect'
    return None


if __name__ == "__main__":
    if "--harvest" in sys.argv:
        import winio
        h = winio.find_dosbox()
        harvest(h)
        ocr.save_glyphs()
