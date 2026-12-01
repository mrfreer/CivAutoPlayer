"""Verified startup-menu labels; this menu uses a different font from gameplay."""
import json
from pathlib import Path
from PIL import Image
import menus

def choice(frame,civilization):
    label=civilization.rstrip('s')
    hit=menus.find_text(frame,label)
    if hit is not None:return hit
    # Exact black-text mask from an inspected native 320x200 tribe menu.
    # Unknown labels/layouts fail closed and final ownership is verified in memory.
    if not isinstance(frame.img,Image.Image):return None
    path=Path(__file__).with_name('tribe_labels.json')
    if not path.exists():return None
    template=json.loads(path.read_text()).get(label)
    if template is None:return None
    x,y,x1,y1=template['box']
    actual=[int(p==(0,0,0)) for p in frame.img.convert('RGB').crop((x,y,x1,y1)).getdata()]
    return (y,x) if actual==template['black_mask'] else None
