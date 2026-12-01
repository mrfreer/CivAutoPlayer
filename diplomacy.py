"""Read the option area separately from the leader's animated portrait."""
import hashlib
from collections import Counter


def text_ink(color):
    """Black option text and dark-red narration, excluding paper/highlights."""
    return max(color) < 128


def is_scene(frame):
    """Leader scene by paper texture, enclosing rules, and decorated rails.

    Portrait, civilization, text, and exact paper palette are deliberately
    absent from this contract. Neutral dialogs and flat fills do not qualify.
    """
    px = frame.px
    background = {c for c, _ in Counter(px[x, y] for x in range(49, 290)
                  for y in range(192, 196)).most_common(2)}
    paper = sum(px[x, y] in background for x in range(40, 280, 4)
                for y in range(140, 194, 3))
    rules = 0
    for y in (133, 134, 135, 197, 198, 199):
        row = Counter(px[x, y] for x in range(32, 288))
        color, count = row.most_common(1)[0]
        rules += count >= 200
    # Modern leader panels reuse detailed rails with only four colors.
    # Require spatial decoration rather than a large palette: both rails
    # must have repeated vertical edges, in addition to enclosing rules.
    rails = all(
        len({px[x, y] for x in xs for y in range(140, 194, 2)}) >= 4
        and sum(px[x, y] != px[x, y + 1] for x in xs
                for y in range(140, 193)) >= 100
        for xs in (range(0, 28, 2), range(292, 320, 2)))
    # Long demands and highlighted options cover more paper with ink. Keep
    # the independent frame/rail tests; text density may occupy ~45% here.
    return paper >= 600 and rules >= 4 and rails


# 'Welcome' in Civ's diplomacy font, from a captured conversation menu.
# Kept separate from the status-panel OCR, which uses a different font.
WELCOME = (2, 14, 62, 120, 226, 78, 62, 122, 224, 58, 14, 2, 0,
           112, 168, 168, 16, 0, 130, 254, 128, 0, 112, 136, 136, 80,
           0, 112, 136, 136, 112, 0, 136, 240, 136, 8, 112, 136, 8,
           112, 128, 0, 112, 168, 168, 16)

# Civ varies the leader-dialog font. These observed prefixes all say
# 'Welcome'; a valid bullet and highlight are still required by the caller.
WELCOME_FONTS = {WELCOME,
    (4, 2, 58, 70, 128, 122, 70, 128, 66, 62, 0, 112, 168, 168, 176, 0,
     4, 130, 254, 128, 0, 112, 136, 136, 80, 0, 112, 136, 136, 112, 0,
     16, 8, 248, 144, 8, 240, 16, 136, 200, 176, 0, 112, 168, 168, 176),
    (2, 14, 60, 240, 224, 48, 48, 224, 240, 60, 14, 2, 0, 224, 240, 176,
     184, 184, 0, 0, 254, 254, 0, 32, 112, 80, 216, 136, 136, 0, 32,
     112, 216, 136, 216, 112, 32, 0, 248, 248, 24, 248, 248, 24, 248, 240)}


def options(frame):
    px = frame.px
    rows = []
    bullet = ((False, True, True, True, False), (True,) * 5,
              (True,) * 5, (False, True, True, True, False))
    for y in range(140, 191):
        ink = px[44, y + 1]
        if not text_ink(ink):
            continue
        shape = tuple(tuple(px[x, y + dy] == ink for x in range(42, 47))
                      for dy in range(4))
        if shape == bullet:
            rows.append(y - 2)
    return rows


def peace_choice(frame, rows):
    """Return (option index, reason), or None for an unrecognised menu."""
    px = frame.px
    for i, y in enumerate(rows):
        # The bullet supplies this row's exact ink color. A broad darkness
        # mask would also read the paper's decorative texture as letters.
        ink = px[44, y + 3]
        columns = tuple(sum((px[x, y + dy] == ink) << dy
                            for dy in range(8)) for x in range(51, 97))
        if columns in WELCOME_FONTS:
            return i, "welcome peace"
    if len(rows) == 2:
        # Civ's two-answer demands put acceptance second, except the long,
        # unquoted refusal to join a war, which is the first answer.
        y = rows[0]
        ink = px[44, y + 3]
        cols = [x for x in range(49, 290)
                if any(px[x, yy] == ink for yy in range(y, y + 8))]
        quoted = bool(cols) and all(px[cols[0], yy] != ink
                                   for yy in range(y + 5, y + 8))
        if cols and not quoted and cols[-1] - cols[0] > 90:
            return 0, "stay out of their war"
        return 1, "accept peaceful offer or demand"
    return None


# Independently labelled words from the observed treaty offer; portrait and
# paper colors are excluded. Match choices plus both treaty words, not one scene hash.
PEACE_WORD_FAMILIES = ({'peace': (8, 248, 136, 136, 112, 0, 112, 168, 168, 16, 0, 80, 168, 168, 240, 128, 0, 112, 136, 136, 80, 0, 112, 168, 168, 16), 'treaty': (12, 127, 140, 72, 0, 136, 240, 136, 24, 0, 112, 168, 168, 16, 0, 80, 168, 168, 240, 128, 0, 8, 126, 136, 72, 0, 8, 56, 64, 200, 56, 8), 'reject': (130, 254, 254, 146, 114, 236, 128, 0, 112, 168, 168, 16, 1, 2, 3, 8, 250, 0, 112, 168, 168, 16, 0, 112, 136, 136, 80, 0, 8, 126, 136, 72), 'accept': (128, 224, 248, 190, 46, 184, 224, 128, 0, 112, 136, 136, 80, 2, 116, 140, 139, 80, 0, 112, 168, 168, 16, 0, 8, 248, 136, 136, 112, 0, 8, 126, 136, 72)}, {'peace': (16, 8, 248, 144, 136, 112, 0, 0, 112, 168, 168, 176, 0, 112, 136, 72, 112, 128, 64, 0, 112, 136, 136, 80, 0, 112, 168, 168, 176), 'treaty': (112, 136, 72, 112, 128, 64, 1, 2, 3, 0, 0, 8, 126, 136, 136, 64, 0, 16, 136, 248, 144, 8, 16, 0, 112, 168, 168, 176, 0, 112, 136, 72, 112, 128, 64, 0, 8, 126, 136, 136, 64, 0, 16, 8, 120, 128, 192, 56, 8), 'reject': (4, 2, 2, 254, 34, 98, 148, 136, 64, 0, 112, 168, 169, 178, 2, 17, 8, 8, 250, 0, 112, 168, 168, 176, 0, 112, 136, 136, 80, 0, 8, 126, 136, 136, 64), 'accept': (248, 36, 34, 36, 120, 128, 128, 64, 0, 112, 136, 136, 80, 0, 112, 137, 138, 82, 1, 112, 168, 168, 176, 0, 16, 8, 248, 144, 136, 112, 0, 0, 8, 126, 136, 136, 64)}, {'peace': (1, 253), 'treaty': (4, 247), 'reject': (254, 254, 18, 58, 110, 204, 132, 0, 224, 240, 176, 184, 184, 0, 0, 2, 2, 250, 251, 1, 224, 240, 176, 184, 184, 0, 32, 112, 80, 216, 136, 136, 0, 254, 254, 200, 72, 72), 'accept': (128, 224, 120, 30, 30, 120, 224, 128, 0, 32, 112, 80, 216, 136, 138, 2, 34, 115, 81, 216, 136, 136, 0, 224, 240, 176, 184, 184, 0, 248, 248, 216, 80, 112, 32, 0, 254, 254, 200, 72, 72)}, {'peace': (1, 253), 'treaty': (4, 247), 'reject': (4, 2, 2, 254, 34, 98, 148, 136, 64, 0, 112, 168, 169, 178, 2, 17, 8, 8, 250, 0, 112, 168, 168, 176, 0, 112, 136, 136, 80, 0, 8, 126, 136, 136, 64), 'accept': (248, 36, 34, 36, 120, 128, 128, 64, 0, 112, 136, 136, 80, 0, 112, 137, 138, 82, 1, 112, 168, 168, 176, 0, 16, 8, 248, 144, 136, 112, 0, 0, 8, 126, 136, 136, 64)})


def verified_peace_offer(frame,rows):
    if len(rows)!=2:return False
    def columns(y,x0=40,x1=290):
        return tuple(sum(text_ink(frame.px[x,y+dy])<<dy for dy in range(8)) for x in range(x0,x1))
    def contains(line,word):
        return any(line[i:i+len(word)]==word for i in range(len(line)-len(word)+1))
    caption=[columns(y) for y in range(140,rows[0],8)]
    caption += [columns(y) for y in range(143,rows[0],8)]
    for family in PEACE_WORD_FAMILIES:
        if (contains(columns(rows[0],49,110),family['reject'])
                and contains(columns(rows[1],49,110),family['accept'])
                and all(any(contains(line,family[word]) for line in caption) for word in ('peace','treaty'))):
            return True
    return False


# Negative reply prefixes are labelled from actual dialogs. They generalize
# across the changing technology, tribute amount or third-party nation name.
CAMPAIGN_REFUSAL_PREFIXES = (('never', (14, 0, 130, 254, 142, 28, 56, 114, 254, 130, 0, 112, 168, 168, 16, 0, 8, 56, 64, 200, 56, 8, 0, 112, 168, 168, 16, 0, 136, 240, 136, 24, 0, 0, 192)), ('no_babylon', (14, 0, 2, 2, 252, 2, 194, 164, 152, 0, 112, 136, 136, 112, 0, 0, 192)), ('no_china', (14, 0, 254, 254, 12, 24, 48, 254, 254, 0, 32, 112, 216, 136, 216, 112, 32, 0, 128, 192)), ('no_germany', (14, 0, 130, 254, 142, 28, 56, 114, 254, 130, 0, 112, 136, 136, 112, 0, 0, 192)), ('ignore_threat', (14, 0, 4, 2, 58, 70, 128, 122, 70, 128, 66, 62, 0, 112, 168, 168, 176, 0, 0, 0, 0, 0, 16, 136, 250, 128, 0, 112, 136, 136, 248, 8, 16, 0, 8, 248, 144, 8, 200, 176, 128, 0, 112, 136, 136, 112, 0, 16, 136, 248, 144, 8, 16, 0, 112, 168, 168, 176)), ('ignore_america', (14, 0, 2, 14, 62, 120, 226, 78, 62, 122, 224, 58, 14, 2, 0, 112, 168, 168, 16, 0, 0, 0, 0, 0, 0, 0, 136, 250, 128, 0, 0, 112, 136, 136, 244, 0, 136, 240, 136, 8, 112, 128, 0, 112, 136, 136, 112, 0, 136, 240, 136, 24, 0, 112, 168, 168, 16)), ('laugh_babylon', (14, 0, 4, 2, 58, 70, 128, 122, 70, 128, 66, 62, 0, 112, 168, 168, 176, 0, 0, 0, 0, 0, 4, 130, 254, 128, 0, 112, 136, 72, 112, 128, 64, 0, 8, 104, 152, 128, 72, 248, 0, 112, 136, 136, 248, 8, 16, 0, 68, 131, 254, 18, 9, 200, 176, 128)), ('ignore_china', (14, 0, 2, 14, 60, 240, 224, 48, 48, 224, 240, 60, 14, 2, 0, 224, 240, 176, 184, 184, 0, 0, 0, 0, 0, 248, 248, 0, 32, 112, 80, 216, 248, 248, 0, 248, 248, 48, 24, 248, 240, 0, 32, 112, 216, 136, 216, 112, 32, 0, 248, 248, 48, 24, 8, 0, 224, 240, 176, 184, 184)), ('ignore_germany', (14, 0, 2, 14, 62, 120, 226, 78, 62, 122, 224, 58, 14, 2, 0, 112, 168, 168, 16, 0, 0, 0, 0, 0, 0, 0, 136, 250, 128, 0, 0, 112, 136, 136, 244, 0, 136, 240, 136, 8, 112, 128, 0, 112, 136, 136, 112, 0, 136, 240, 136, 24, 0, 112, 168, 168, 16)), ('never_mongol', (14, 0, 2, 2, 252, 2, 194, 164, 152, 0, 112, 168, 168, 176, 0, 16, 8, 56, 104, 128, 104, 56, 8, 0, 112, 168, 168, 176, 0, 16, 136, 248, 144, 8, 16, 0, 0, 192)))


def campaign_refusal(frame,rows):
    if len(rows)!=2:return None
    cols=[sum(text_ink(frame.px[x,rows[0]+dy])<<dy for dy in range(8)) for x in range(49,290)]
    while cols and cols[0]==0:cols.pop(0)
    for label,pattern in CAMPAIGN_REFUSAL_PREFIXES:
        if tuple(cols[:len(pattern)])==pattern:return 0,'decline agreement during aggressive campaign ('+label+')'
    return None


def campaign_choice(frame, rows):
    """Decline verified agreements while an aggressive campaign is active.

    Negative reply prefixes and treaty word contracts ignore changing tech,
    prices, nations and portraits. Unseen replies retain the baseline policy.
    """
    refusal=campaign_refusal(frame,rows)
    if refusal is not None:return refusal
    if verified_peace_offer(frame,rows):
        return 0, 'continue aggressive campaign (verified peace and treaty choices)'
    if rows == [167,175] and signature(frame).hex() == '3c53be6a362f087f10bb03bb9641156e3f9a572870a54b56ccc67f34082fb266':
        return 0, 'continue active aggressive campaign (verified treaty refusal)'
    return peace_choice(frame,rows)


def highlighted(frame, rows):
    """Selected fill differs from the paper, whether lighter or darker."""
    if not rows:
        return None
    paper = Counter(frame.px[x, y] for x in range(49, 290)
                    for y in range(192, 196) if not text_ink(frame.px[x, y]))
    background = {color for color, _ in paper.most_common(2)}
    scores = [sum(frame.px[x, y] != frame.px[44, top + 3] and frame.px[x, y] not in background
                  for y in range(top, top + 8) for x in range(40, 48)) for top in rows]
    ranked = sorted(range(len(rows)), key=scores.__getitem__, reverse=True)
    winner = ranked[0]
    runner_up = scores[ranked[1]] if len(rows) > 1 else 0
    return winner if scores[winner] >= 12 and scores[winner] - runner_up >= 8 else None


def signature(frame):
    # Exclude portraits and mouse pointers above the text. Highlight colours
    # change, but the black/red text shapes remain the same.
    return hashlib.sha256(bytes(text_ink(frame.px[x, y])
                                for y in range(140, 194)
                                for x in range(49, 290))).digest()


def emissary_signature(frame):
    """Recognized invitation text only: exclude map, blinking units and Yes fill."""
    if not frame.emissary_prompt():return None
    import menus
    header=menus.find_text(frame,'An emissary from the',ink=(235,235,235))
    question=menus.find_text(frame,'Will you receive him?',ink=(235,235,235))
    if not header or not question:return None
    y,x=header
    # The verified header itself requires 19 six-pixel character cells. That
    # width lies inside every supported invitation, including shorter nations.
    return hashlib.sha256(bytes(frame.px[xx,yy]==(235,235,235)
        for yy in range(y+8,question[0]+8) for xx in range(x,min(320,x+114)))).digest()


class ProgressGuard:
    """Bound retries on an unchanged semantic menu, independent of animation."""
    def __init__(self, limit=2):
        self.limit = limit
        self.last = None
        self.repeats = 0

    def allow(self, signature):
        self.repeats = self.repeats + 1 if signature == self.last else 1
        self.last = signature
        return self.repeats <= self.limit
