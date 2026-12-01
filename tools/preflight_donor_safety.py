from pathlib import Path
import json,sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import gamestate,donor_safety
from civbot import Bot
receipt=json.loads((ROOT/'build/defense-priority-starts-latest.json').read_text());start=Path(receipt['starts'][0]['saved'])
s=gamestate.Snapshot((start.parent/'snapshot.bin').read_bytes());me=1
c=next(c for c in s.cities(me) if c['name']=='Coventry');u=next(u for u in s.units(me) if u['id']==28)
hostile={c for c in range(8) if c!=me and(c==0 or not s.diplomacy(me,c)['peace'])}
e=donor_safety.assess(c,u,s.units(),s.cities(),me,hostile,Bot.map_dist)
result=dict(start=str(start),native_turn=s.native_turn,donor=c['name'],unit_id=u['id'],evidence=e)
(ROOT/'build/donor-safety-preflight.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
assert e['available'] and e['veto'],'Treatment must have a real opportunity in the predeclared start'
