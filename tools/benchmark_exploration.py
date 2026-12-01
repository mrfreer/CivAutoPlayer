"""Paired geometry-only scout simulation; no game performance or training claim."""
from pathlib import Path
import json,sys,random,collections,importlib.util,time,hashlib
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import exploration
spec=importlib.util.spec_from_file_location('baseline_exploration',ROOT/'build/exploration-old-planner.py')
baseline=importlib.util.module_from_spec(spec);spec.loader.exec_module(baseline)

def component(truth,start,w,h):
 q=[start];seen={start}
 while q:
  x,y=q.pop()
  for dx,dy in exploration.DIRS:
   n=((x+dx)%w,y+dy)
   if 0<=n[1]<h and n not in seen and truth.get(n)=='L':seen.add(n);q.append(n)
 return seen

def generated(seed,w=32,h=24):
 rng=random.Random(seed)
 truth={(x,y):'L' if rng.random()<.61 and 1<y<h-2 else 'W' for x in range(w) for y in range(h)}
 for _ in range(2):
  truth={sq:('L' if sum(truth.get(((sq[0]+dx)%w,sq[1]+dy))=='L' for dx,dy in exploration.DIRS)>=4 else 'W') for sq in truth}
 land=[sq for sq,k in truth.items() if k=='L']
 start=max(land,key=lambda sq:len(component(truth,sq,w,h)))
 return dict(name='generated-'+str(seed),truth=truth,start=start,width=w,height=h)

def simulate(module,case,turns=80):
 w,h=case['width'],case['height'];truth=case['truth'];m=module.Map(w,h)
 positions={1:case['start'],2:case['start']};history={u:[] for u in positions}
 def reveal(sq):
  for dx,dy in ((0,0),)+exploration.DIRS:
   n=((sq[0]+dx)%w,sq[1]+dy)
   if n in truth:m.known[n]=truth[n]
 reveal(case['start']);initial=len(m.known);waits=returns=overlap=orders=changes=0;old_goals={}
 started=time.perf_counter()
 for turn in range(1,turns+1):
  for uid in positions:
   kwargs=dict(turn=turn)
   if module is exploration:kwargs['team']=dict(positions)
   before=positions[uid];choice=m.choose(before,uid,**kwargs)
   if choice is None:waits+=1;continue
   orders+=1;dx,dy=choice['direction'];n=((before[0]+dx)%w,before[1]+dy)
   assert truth[n]=='L' and n in m.known,'Planner used hidden or impassable ground'
   if history[uid] and n==history[uid][-1]:returns+=1
   history[uid].append(before);positions[uid]=n;reveal(n)
   old=old_goals.get(uid)
   if old and old!=choice['target'] and any(k not in m.known for k,_ in m.neighbors(old)):changes+=1
   old_goals[uid]=choice['target']
  overlap+=positions[1]==positions[2]
 possible=component(truth,case['start'],w,h)
 visible=set(possible)
 for sq in possible:visible.update(n for n,_ in m.neighbors(sq))
 return dict(new_tiles=len(m.known)-initial,coverage=round(len(set(m.known)&visible)/len(visible),4),
   moves=orders,waits=waits,immediate_returns=returns,co_location_turns=overlap,
   premature_goal_changes=changes,simulation_seconds=round(time.perf_counter()-started,3))

cases=[generated(seed) for seed in range(40,48)]
# The real map's hidden geography belongs only to the simulation environment.
try:
 import gamestate,terrain
 survey=Path(json.loads((ROOT/'build/surprise-scenario-survey-latest.json').read_text())['output'])/'start-02'
 world=terrain.WorldMap((survey/'terrain.bin').read_bytes());s=gamestate.Snapshot((survey/'snapshot.bin').read_bytes())
 truth={(x,y):'L' if world.is_land(x,y) else 'W' for x in range(80) for y in range(50)}
 for city in s.cities(1)[:3]:cases.append(dict(name='native-geography-'+city['name'],truth=truth,start=(city['x'],city['y']),width=80,height=50))
except FileNotFoundError:pass
rows=[]
for case in cases:
 row=dict(case=case['name'],baseline=simulate(baseline,case),candidate=simulate(exploration,case))
 rows.append(row);print(json.dumps(row),flush=True)
totals={arm:{k:sum(r[arm][k] for r in rows) for k in ('new_tiles','moves','immediate_returns','co_location_turns','premature_goal_changes')} for arm in ('baseline','candidate')}
result=dict(diagnostic_only=True,training_allowed=False,assumptions='Two scouts, one cell per turn, adjacent reveal, static terrain, no enemies or road movement bonuses. Real-game benefit unproven.',
 cases=rows,totals=totals,source_sha256={n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in ('exploration.py','build/exploration-old-planner.py')})
(ROOT/'build/exploration-planner-comparison.json').write_text(json.dumps(result,indent=2));print(json.dumps(totals,indent=2),flush=True)
