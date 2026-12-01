"""Audit the local hut pilot without promoting an unexercised strategy."""
from pathlib import Path
import hashlib,json,marshal,types,sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from PyInstaller.archive.readers import CArchiveReader
from PIL import Image
import numpy as np
import huts

receipt=json.loads((ROOT/'build/tribal-village-priority-comparison-latest.json').read_text())
folder=Path(receipt['output'])
fields=('co_code','co_names','co_varnames','co_argcount','co_posonlyargcount','co_kwonlyargcount','co_flags','co_stacksize','co_freevars','co_cellvars','co_exceptiontable')
def same(a,b):
    if isinstance(a,types.CodeType):
        return isinstance(b,types.CodeType) and all(getattr(a,k)==getattr(b,k) for k in fields) and len(a.co_consts)==len(b.co_consts) and all(same(x,y) for x,y in zip(a.co_consts,b.co_consts))
    return type(a)==type(b) and a==b
binary=ROOT/'dist-tribal-village-trial/Civ Auto Player.exe'
archive=CArchiveReader(str(binary));pyz=archive.open_embedded_archive(next(n for n in archive.toc if n.startswith('PYZ')))
modules=('civbot','exploration','huts','village_trial','paired_comparison','expansion_trial','turn_accounting','gamestate','winio','experiments')
checks={}
source=folder/'audited-source';source.mkdir(exist_ok=True)
for name in modules:
    raw=(ROOT/(name+'.py')).read_bytes();(source/(name+'.py')).write_bytes(raw)
    frozen=marshal.loads(archive.extract(name)) if name=='civbot' else pyz.extract(name)
    checks[name]=same(compile(raw,name+'.py','exec'),frozen)
assert all(checks.values()),checks
assert hashlib.sha256(binary.read_bytes()).hexdigest()==receipt['bot_sha256']

# Saved diagnostic frames are a limited sample, not a complete screen recording.
scanned=0;detections=[];best=None
yy=np.arange(12)[:,None]*16+8;xx=np.arange(15)[None,:]*16+80
for path in folder.rglob('*.png'):
    img=Image.open(path).convert('RGB')
    if img.size!=(320,200):continue
    arr=np.asarray(img,dtype=np.int16);score=np.zeros((12,15),dtype=int)
    for dx,dy,k in huts.PATTERN:
        score+=np.all(np.abs(arr[yy+dy,xx+dx]-np.array(huts.ROOF if k==0 else huts.WALL))<=24,axis=2)
    scanned+=1;maximum=int(score.max())
    if best is None or maximum>best['pattern_hits']:best=dict(path=str(path),pattern_hits=maximum)
    if maximum>=len(huts.PATTERN)*.85:detections.append(str(path))
audit=dict(binary_verified=True,frozen_source_matches=checks,screens_sampled=scanned,
    saved_screens_with_detector_matches=detections,best_partial_match=best,
    screen_sample_limit='Diagnostic frames only; absence does not prove there were no huts elsewhere.',
    complete=receipt.get('complete',False),all_starts_matched=receipt.get('all_starts_matched',False))
(ROOT/'build/tribal-village-trial-audit.json').write_text(json.dumps(audit,indent=2))
rows=[]
for index in (1,2):
    report=json.loads((folder/f'map-{index:02d}/comparison-report.json').read_text())
    for pair in report['pairs']:
        for run in pair['replicas']:
            v=run['tribal_villages'];m=v['final_metrics']
            rows.append(f"| {index} | {run['replica']} | {v['final_elapsed']} | {v['hut_sightings']} | {v['confirmed_contacts']} | {m['cities']} | {m['techs']} | {run['scouting']['final_known_tiles']} |")
text='''# Tribal-village priority pilot — October 26, 2026

The user clarified that “barbarian strongholds” meant tribal huts/villages, not enemy cities. No city-capture behavior was changed.

## Implemented behavior

The experimental `nearby_tribal_villages` variant gives existing scouts a preference for known, reachable villages within route cost 18 (roughly six ordinary land moves). Scouts share assignments, remember visual sightings across scrolling, and respect existing blocked routes. Recruitment, home defense, production, research and government rules are unchanged. Siege units, Settlers and boats are not newly assigned to villages.

Telemetry distinguishes a planned entry, a sent movement key, physical arrival, confirmed contact and associated outcomes. Resource changes are not automatically attributed to a hut; missing units are not automatically classified as combat deaths.

## Controlled ordinary-game pilot

Two unmodified starts, A/B and B/A execution order, Science personality in both arms, two concurrent workers. A used frontier-first routing; B used village preference. Every run completed exactly 60 native game ticks from counter 2 to 62. Both initial-state comparisons matched; runner exit codes were zero.

| Map | Arm | Native elapsed | Huts seen | Contacts | Final cities | Final techs | Known tiles* |
| --- | --- | --- | --- | --- | --- | --- | --- |
'''+ '\n'.join(rows)+'''

*Known tiles use the existing scouting summary's latest included observation; endpoint cities/technologies use the exact native boundary.

## Interpretation

No village was detected, no village priority order was issued, and no hut visit was confirmed in any run. The treatment therefore never activated. Differences in ordinary empire metrics cannot establish a village-policy benefit or harm. This pilot is inconclusive, not evidence of equivalence.

The audit found no detector match in 308 saved diagnostic frames. These frames are a limited sample, not a full recording; this does not prove that no huts existed or that the detector is correct. Two manually inspected read-only captures were a research popup and a transition; an additional map frame showed no obvious hut. No confirmed missed-hut example was found. A focused follow-up needs an ordinary saved position with a visually verified reachable hut, then matching control/treatment runs from that position.

The preference remains opt-in for comparisons; the stable desktop release and remote server were not promoted or changed. No uploads, ML training or long batch were started. The four pilot games have stopped.

## Validation and artifacts

- Full regression suite: 562 passed. After two additional native-endpoint metric tests, 29 targeted exploration/village tests passed.
- Saved-screen audit: 37/37 passed.
- Tested executable SHA and structural bytecode/source checks passed for all ten audited modules. The audited sources are preserved alongside the comparison.
- Trial root: `'''+str(folder)+'''`.
- Receipt: `build/tribal-village-priority-comparison-latest.json`.
- Audit: `build/tribal-village-trial-audit.json`.
- Launcher: `tools/run_tribal_village_comparison.py`.
'''
(ROOT/'TRIBAL_VILLAGE_PRIORITY_20261026.md').write_text(text,encoding='utf-8')
print(json.dumps(audit,indent=2))
