"""Replay recorded selection bursts with their own read-only terminal snapshots."""
from pathlib import Path
import json,sys
from unittest.mock import Mock
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from PIL import Image
import gamestate
from civbot import Bot,Frame,UnitInfo
rows=[]
for p in (ROOT/'batches/attacking-12hour-20261025T022459Z').glob('worker-*/trials/attempt-*/episodes/*/diagnostics/identity-terminal/selection.json'):
 d=json.loads(p.read_text());raw=gamestate.Snapshot(p.with_name('snapshot.bin').read_bytes())
 class CapturedState:
  year=raw.year
  def units(self,*a):return d['units']
  def cities(self,*a):return d['cities']
  def selected_unit_id(self,me):return raw.selected_unit_id(me)
  def selection_signature(self):return raw.selection_signature()
  def civ_id(self,name):return raw.civ_id(name)
 state=CapturedState();frames=[Frame(Image.open(f).convert('RGB')) for f in sorted(p.parent.glob('frame-*.png'))]
 b=Bot.__new__(Bot);b.recorder=None;b.state=None;b.turns_seen={d['turn']};b.treaty_block=False
 b.snap=Mock(return_value=state);b.my_civ=Mock(return_value=d['civ']);b.press=Mock()
 b.grab=Mock(side_effect=[frames[0],frames[-1]])
 cities={(x,y) for y in range(12) for x in range(15) if frames[-1].is_city_tile(x,y)}
 b.locate_active=Mock(return_value=(frames[1:-1],None,cities))
 captured=Bot.read_unit_selection(b)
 b.identity_acquisition_since=-100;b.identity_wait_sent=True;b.identity_wait_attempted=True
 b.selection_acquired(resolved=False)
 b.read_unit_selection=Mock(return_value=captured)
 b.handle_unit(captured[0]);b.press.assert_not_called()
 b.grab=Mock(side_effect=[frames[-1],frames[-1]])
 b.locate_active=Mock(return_value=([frames[-1]]*6,None,cities))
 stable=Bot.read_unit_selection(b)
 row=dict(worker=p.parts[-8],attempt=p.parts[-6],captured_reason=captured[-1],
          stable_reason=stable[-1],orders_sent=b.press.call_count,
          passed=captured[-1]=='selection_changed' and stable[-1] is None and b.press.call_count==0)
 rows.append(row)
result=dict(diagnostic_only=True,training_allowed=False,cases=rows,passed=len(rows)==3 and all(r['passed'] for r in rows))
(ROOT/'build/handoff-burst-replay.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
sys.exit(0 if result['passed'] else 1)
