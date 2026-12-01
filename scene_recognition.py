"""Recognize scene artwork and verified text beneath animation.

Assets come from the user's installed game, not from captured leader variants.
Missing assets disable recognition rather than enabling a generic key fallback.
Scene text glyphs are extracted separately from verified captured messages.
"""
from functools import lru_cache
import json
import re
from pathlib import Path
import sys
import numpy as np
import picfile
import ocr


@lru_cache(maxsize=1)
def scene_fonts():
    root=Path(sys._MEIPASS) if getattr(sys,'frozen',False) else Path(__file__).parent
    try:
        return json.loads((root/'scene_text_glyphs.json').read_text())['fonts']
    except (OSError,ValueError,KeyError):
        return {}


def scene_text(frame,font,x0,x1,y,h,ink):
    glyphs=scene_fonts().get(font,{})
    return ''.join(' ' if key is None else glyphs.get(key,'?')
                   for _,key in ocr.segment(frame.px,x0,x1,y,h=h,ink=ink))


def informational(frame):
    """Text contracts for scenes without choices, independent of leader art."""
    greeting=scene_text(frame,'greeting',40,240,144,8,(235,235,235))
    if greeting=='We welcome the friendship of the':
        # The complete known phrase plus a painted lower line. A partial
        # page or an empty-text portrait must not receive acknowledgement.
        if sum(frame.px[x,y]==(235,235,235) for y in range(160,175) for x in range(40,235))>=100:
            return 'leader welcome acknowledgement'
    title=scene_text(frame,'scene_title',0,320,4,11,(0,0,0))
    if re.fullmatch(r'.+ founded: [0-9?]+ [AB?][CD?]\.',title):
        # Require the large coloured city landscape beneath the title.
        painted=sum(max(frame.px[x,y])-min(frame.px[x,y])>20
                    for y in range(25,190,4) for x in range(0,320,4))
        if painted>=2000:
            return 'city founding animation'
    return None


@lru_cache(maxsize=4)
def artwork(name):
    import os
    candidates = []
    if getattr(sys, 'frozen', False):
        candidates.append(Path(sys._MEIPASS) / 'scene_assets')
    else:
        env_dir = os.environ.get('CIV_GAME_DIR')
        if env_dir:
            candidates.append(Path(env_dir))
        here = Path(__file__).parent
        latest = here / 'build' / 'worker-package-latest.json'
        try:
            if latest.is_file():
                pkg = Path(json.loads(latest.read_text(encoding='utf-8'))['folder']) / 'game'
                candidates.append(pkg)
        except (OSError, ValueError, KeyError):
            pass
        candidates.append(Path.home() / 'Downloads' / 'CIVILIZATION')
    for root in candidates:
        path = root / name
        try:
            if path.is_file():
                return np.asarray(picfile.load(path), dtype=np.int16)
        except (OSError, ValueError):
            continue
    return None


def ending(frame):
    # KING.TXT's *ARCH block identifies this as the civilization epilogue.
    # The user verified that this scene means the player lost.
    asset = artwork('ARCH.PIC')
    if asset is None:
        return None
    actual = np.asarray(frame.img, dtype=np.int16)
    if actual.shape != asset.shape:
        return None
    # Narration changes above y=40. Require distributed agreement in all four
    # quadrants below it, not a match to a tiny logo or a plain background.
    same = np.max(np.abs(actual[40:] - asset[40:]), axis=2) <= 8
    tiles = [same[y:y+80, x:x+160].mean() for y in (0, 80) for x in (0, 160)]
    if min(tiles) >= .96:
        return {'kind': 'archaeology_epilogue', 'asset': 'ARCH.PIC',
                'artwork_agreement': round(float(same.mean()), 4)}
    return None
