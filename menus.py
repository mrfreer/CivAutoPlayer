"""Find and read Civ's list menus (science, luxuries, government, ...)."""
import ocr

INK = (0, 0, 0)


def unknown_city_dialog(frame):
    """Find City's rejected lookup leaves a white entry overlay on the map."""
    px=frame.px
    if not (all(px[x,y]==INK for y in (88,101) for x in range(66,203))
            and all(px[x,y]==INK for x in (66,202) for y in range(88,102))
            and all(px[x,79]==(235,235,235) for x in range(65,288))):
        return None
    if ocr.read_line(px,65,288,80,learn=False).strip()!='Unknown city.':return None
    return {'name':ocr.read_line(px,67,201,91,learn=False).strip()}


def city_name_dialog(frame):
    """Civ's white name-entry overlay has no enclosing black dialog frame."""
    px=frame.px
    # Require the intact input rectangle, white dialog body, and exact title.
    if not (all(px[x,y]==INK for y in (95,108) for x in range(88,193))
            and all(px[x,y]==INK for x in (88,192) for y in range(95,109))
            and all(px[x,94]==(235,235,235) for x in range(81,240))):
        return None
    title=ocr.read_line(px,81,239,82,learn=False).strip()
    if title!='City Name...':return None
    return dict(name=ocr.read_line(px,90,191,98,learn=False).strip())


def dialog_bounds(frame, x, y):
    """Find the closed black frame around a point in a stippled gray dialog.

    Return text-safe interior bounds. Borders must never enter OCR, even when
    a learned glyph happens to recognize them as a letter.
    """
    px = frame.px
    if px[x, y] == INK:
        return None
    left = right = x
    while left > 0 and px[left, y] != INK:
        left -= 1
    while right < 319 and px[right, y] != INK:
        right += 1
    if not 35 <= right - left <= 300:
        return None
    # The top/bottom black rule can merge with unexplored black map pixels.
    # Infer horizontal limits from the title row, never the maximal black run.
    width = right - left + 1
    tops = [yy for yy in range(y - 1, max(-1, y - 120), -1)
            if sum(px[xx, yy] == INK for xx in range(left, right + 1)) >= width * .98]
    if not tops:
        return None
    top = tops[0]
    for bottom in range(y + 8, 200):
        if sum(px[xx, bottom] == INK for xx in range(left, right + 1)) < width * .98:
            continue
        height = bottom - top + 1
        if any(sum(px[xx, yy] == INK for yy in range(top, bottom + 1)) < height * .95
               for xx in (left, right)):
            continue
        colors = [px[xx, yy] for xx in range(left + 2, right - 1, 3)
                  for yy in range(top + 2, bottom - 1, 3)]
        gray = sum(80 <= min(c) <= max(c) <= 180 and max(c) - min(c) <= 5 for c in colors)
        if colors and gray >= .45 * len(colors):
            return left + 2, top + 2, right - 1, bottom - 1
    return None


def map_dialog_bounds(frame):
    """Find an enclosing gray dialog, not a flat ocean/ice/map colour band."""
    px=frame.px;probed=set()
    # Nested left-side menus have an intact title frame even when their item
    # rows merge into the parent menu. Probe those verified title interiors.
    for x,y in ((30,21),(90,85),(110,77),(160,100)):
        bounds=dialog_bounds(frame,x,y)
        if bounds:return bounds
    # Stippled notices have no 32-pixel flat gray run. Probe their interiors
    # across the map, still requiring a closed black frame and gray body.
    for y in range(24,192,16):
        for x in range(88,320,16):
            c=px[x,y]
            if 80<=min(c)<=max(c)<=180 and max(c)-min(c)<=5:
                bounds=dialog_bounds(frame,x,y)
                if bounds:return bounds
    for y in range(9,200):
        run=0;previous=None;start=0
        for x in range(320):
            color=px[x,y]
            if color==previous:run+=1
            else:run=1;previous=color;start=x
            # Neutral straight rules are only proposals. A closed black frame
            # and gray interior must independently verify the dialog.
            if run==32 and min(color)>=80 and max(color)-min(color)<=8:
                cell=(start//16,y//8)
                if cell in probed:continue
                probed.add(cell)
                for yy in (y,y+2,y+4):
                    if yy>=200:continue
                    bounds=dialog_bounds(frame,(start+x)//2,yy)
                    if bounds:return bounds
    return None


def rows(frame, x0=0, x1=320, y0=8, y1=200, ink=INK):
    """Every line of black text on screen: [(y, chars, text)], top to bottom."""
    px = frame.px
    out = []
    y = y0
    while y <= y1 - ocr.LINE_H:
        if any(px[x, y] == ink for x in range(x0, x1, 2)):
            chars = ocr.read_chars(px, x0, x1, y, ink=ink, learn=False)
            # Glyphs only match at exactly the right baseline, so a few
            # recognised letters means we're aligned on a real text row.
            # Text in different boxes (side panel, dialog) sits on different
            # baselines, so every y is checked rather than jumping a line.
            if sum(c.isalnum() for c, _ in chars) >= 3:
                out.append((y, chars, "".join(c for c, _ in chars)))
        y += 1
    return out


def find_words(frame, vocab, **kw):
    """Rows that resolve to a word in `vocab`: [(word, y, x_click)].

    Unknown glyphs in a matched word are learned on the way.
    """
    px = frame.px
    x0 = kw.get("x0", 0)
    hits = []
    normalized = {''.join(word.split()).casefold(): word for word in vocab}
    for y, chars, text in rows(frame, **kw):
        stripped = text.rstrip(" ?")
        hit = ocr.resolve(stripped, vocab)
        exact_glyph_alignment = True
        if not hit:
            # Civ sometimes renders compound labels without word spacing
            # (MapMaking, RailRoad). Match exact letters, not fuzzy guesses;
            # do not teach glyphs using a differently spaced canonical name.
            for k in range(len(stripped)):
                canonical = normalized.get(''.join(stripped[k:].split()).casefold())
                if canonical:
                    hit = canonical, k
                    exact_glyph_alignment = False
                    break
        if not hit or any(w == hit[0] and abs(y - hy) < 6 for w, hy, _ in hits):
            continue
        word, k = hit
        if exact_glyph_alignment:
            ocr.learn_from(chars[k:k + len(word)], word)
        segs = ocr.segment(px, x0, kw.get("x1", 320), y)
        x = segs[k][0] + 6 if k < len(segs) else 160
        hits.append((word, y, x))
    return hits


def find_text(frame, needle, **kw):
    """First row containing `needle`: (y, x_click) or None."""
    px = frame.px
    for y, chars, text in rows(frame, **kw):
        i = text.find(needle)
        if i >= 0:
            segs = ocr.segment(px, kw.get("x0", 0), kw.get("x1", 320), y,
                               ink=kw.get("ink", INK))
            return y, (segs[i][0] + 6 if i < len(segs) else 160)
    return None


TECHS = [
    "Advanced Flight", "Alphabet", "Astronomy", "Atomic Theory", "Automobile",
    "Banking", "Bridge Building", "Bronze Working", "Ceremonial Burial",
    "Chemistry", "Chivalry", "Code of Laws", "Combustion", "Communism",
    "Computers", "Conscription", "Construction", "Currency", "Democracy",
    "Electricity", "Electronics", "Engineering", "Explosives",
    "Feudalism", "Flight", "Fusion Power", "Genetic Eng", "Gunpowder",
    "Horseback Riding", "Industrialization", "Invention", "Iron Working",
    "Labor Union", "Literacy", "Magnetism", "Map Making", "Masonry",
    "Mass Production", "Mathematics", "Medicine", "Metallurgy", "Monarchy",
    "Mysticism", "Navigation", "Nuclear Fission", "Nuclear Power",
    "Philosophy", "Physics", "Plastics", "Pottery", "Railroad", "Recycling",
    "Refining", "Religion", "Robotics", "Rocketry", "Space Flight",
    "Steam Engine", "Steel", "Superconductor", "The Corporation",
    "The Republic", "The Wheel", "Theory of Gravity", "Trade", "University",
    "Writing",
]

GOVERNMENTS = ["Anarchy", "Despotism", "Monarchy", "Communism", "Republic",
               "Democracy"]


def read_government_menu(frame):
    """Recognise the narrow government dialog independently of its width."""
    title = find_text(frame, "Government", ink=(235, 235, 235))
    if title is None:
        return None
    bounds = dialog_bounds(frame, title[1], title[0])
    if bounds is None:
        return None
    x0, y0, x1, y1 = bounds
    aliases = {"Communist": "Communism", "Democratic": "Democracy"}
    # The dialog overlaps the empire panel on some maps. Read only the
    # dialog's columns, so gold/year text cannot contaminate its rows.
    choices = [(aliases.get(name, name), y, x) for name, y, x in
               find_words(frame, GOVERNMENTS + list(aliases),
                          x0=x0, x1=x1, y0=title[0]+8, y1=y1)
               if y > title[0]]
    if len(choices) < 2 or any(b[1] - a[1] != 8 for a, b in zip(choices, choices[1:])):
        return None
    return "government", choices


def read_science_menu(frame):
    title = find_text(frame, 'Science Advisor', ink=(235, 235, 235))
    if title is None:
        return None
    bounds = dialog_bounds(frame, title[1], title[0])
    if bounds is None:
        return None
    x0, y0, x1, y1 = bounds
    heading = ' '.join(t for _, _, t in rows(frame, x0=x0, x1=x1, y0=y0,
                                            y1=min(y1, title[0]+32), ink=(235,235,235)))
    if 'discovery' not in heading or ('wise men' not in heading and 'scientists' not in heading):
        return None
    choices = find_words(frame, TECHS, x0=x0, x1=x1, y0=title[0]+24, y1=y1)
    return ('science', choices) if len(choices) >= 2 else None
