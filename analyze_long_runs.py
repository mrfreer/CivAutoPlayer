"""Descriptive local run analysis; no uploads or game launches."""
import json,statistics
from pathlib import Path
from collections import Counter,defaultdict
from city_danger_data import distance

def metrics(o):
 cs=o['cities'];us=o['units']; d=o.get('city_danger',{}); hs=d.get('hostile_units',[])
 out=dict(o['metrics']);out['government']=o['government'];out['science']=o.get('science');out['tax']=o.get('tax')
 out['garrisoned_share']=sum(any(u.get('defence',0)>0 and u['x']==c['x'] and u['y']==c['y'] for u in us) for c in cs)/len(cs) if cs else None
 out['defence_per_city']=sum(sum(u.get('defence',0) for u in us if u['x']==c['x'] and u['y']==c['y']) for c in cs)/len(cs) if cs else None
 out['phalanxes']=sum(u['type']=='Phalanx' for u in us)
 out['settlers']=sum(u['type']=='Settlers' for u in us)
 out['threatened']=int(any(distance(c,u)<=6 for c in cs for u in hs)) if d.get('available') and cs else None
 out['enemy_city_distance']=min((distance(c,e) for c in cs for e in d.get('world_cities',[]) if e['owner']!=o['civ']),default=None) if d.get('available') else None
 return out

def describe(rows):
 out={'n':len(rows)}
 for k in ['cities','population','techs','units','gold','disorder_cities','garrisoned_share','defence_per_city','phalanxes','settlers','threatened','enemy_city_distance','science']:
  vs=[r[k] for r in rows if isinstance(r.get(k),(int,float))]
  out[k]={'n':len(vs),'mean':round(statistics.mean(vs),3),'median':statistics.median(vs)} if vs else None
 out['government']=dict(Counter(r.get('government') for r in rows))
 return out

def main():
 runs=json.loads(Path('build/long-run-inventory.json').read_text()); records=[]
 for r in runs:
  n=r['summary']['completed_turns']; outcome=r['outcome']['outcome']
  # Outcome cohorts require gameplay evidence; long technical/interrupted runs remain separately identified.
  cohort='long' if n>=300 else 'early_defeat' if n<=150 and outcome=='confirmed_defeat' else 'middle_defeat' if n<300 and outcome=='confirmed_defeat' else None
  if not cohort:continue
  p=Path(r['directory'])/'events.jsonl'
  if not p.exists():continue
  marks={}; exposure=[]; builds=Counter()
  with p.open(encoding='utf-8') as f:
   for line in f:
    e=json.loads(line); t=e.get('turn',0)
    if e['type']=='observation' and e.get('periodic',True) and e.get('observation'):
     for mark in [20,40,100,200,300,400]:
      if mark<=n and mark<=t<=mark+2 and str(mark) not in marks:marks[str(mark)]=metrics(e['observation'])
     if 1<=t<=40:
      m=metrics(e['observation'])
      if m['threatened'] is not None:exposure.append(m['threatened'])
    if e['type']=='action_result' and e.get('status')=='verified' and t<=40:
     a=e.get('executed_action');builds[str(a)]+=1
  records.append({'id':r['metadata']['run_id'],'cohort':cohort,'turns':n,'outcome':outcome,'code':r['metadata'].get('code',{}).get('id'),'profile':r['metadata'].get('bot_profile','standard'),'directory':r['directory'],'marks':marks,'early_threat_share':sum(exposure)/len(exposure) if exposure else None,'builds40':dict(builds),'final':r['summary']['final'],'max_cities':r['summary'].get('max_cities')})
 result={'inventory_n':len(runs),'inventory_outcomes':dict(Counter(r['outcome']['outcome'] for r in runs)),'records':records,'groups':{}}
 for cohort in ['long','early_defeat','middle_defeat']:
  rr=[r for r in records if r['cohort']==cohort];g={'n':len(rr),'outcomes':dict(Counter(r['outcome'] for r in rr)),'marks':{}}
  for mark in ['20','40','100','200','300','400']:g['marks'][mark]=describe([r['marks'][mark] for r in rr if mark in r['marks']])
  x=[r['early_threat_share'] for r in rr if r['early_threat_share'] is not None];g['early_threat_share']=statistics.mean(x) if x else None
  g['ever_early_threat']=sum(v>0 for v in x)/len(x) if x else None
  result['groups'][cohort]=g
 # Same-code turn-40 comparisons: avoid silently attributing improvements across software versions.
 result['same_code40']=[]
 for code in set(r['code'] for r in records):
  groups={c:[r['marks']['40'] for r in records if r['code']==code and r['cohort']==c and '40'in r['marks']] for c in ['long','early_defeat','middle_defeat']}
  if len(groups['long'])>=5 and len(groups['middle_defeat'])>=5:result['same_code40'].append({'code':code,**{k:describe(v) for k,v in groups.items()}})
 Path('build/long-run-analysis.json').write_text(json.dumps(result,indent=2))
 print(json.dumps({k:v for k,v in result.items() if k not in ['records','same_code40']},indent=2))
 print('same code groups',len(result['same_code40']))
if __name__=='__main__':main()

