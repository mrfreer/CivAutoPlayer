from pathlib import Path
from collections import Counter
import json,sys
from PIL import Image
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from civbot import Frame
import diplomacy
paths=list((ROOT/'batches/attacking-10hour-20261027T162642Z').rglob('*emissary_stalled.png'))
paths+=list((ROOT/'comparisons/learned-defense-priority-20261027T192609Z').rglob('*emissary_stalled.png'))
rows=[]
for path in paths:
    with Image.open(path) as img:frame=Frame(img.convert('RGB').resize((320,200),0))
    signature=diplomacy.emissary_signature(frame)
    rows.append(dict(path=str(path),recognized=signature is not None,signature=signature.hex() if signature else None))
result=dict(frames=len(rows),recognized=sum(r['recognized'] for r in rows),distinct_invitations=len({r['signature'] for r in rows if r['signature']}),rows=rows)
(ROOT/'build/emissary-progress-saved-screen-audit.json').write_text(json.dumps(result,indent=2));print(json.dumps({k:v for k,v in result.items() if k!='rows'}))
assert rows and all(r['recognized'] for r in rows)
