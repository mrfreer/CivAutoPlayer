"""Ten native turns in two matched replicas through the frozen worker backend."""
from pathlib import Path
from datetime import datetime,timezone
import json,subprocess,sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import paired_comparison
package=Path(json.loads((ROOT/'build/all-profiles-offense-candidate.json').read_text())['folder'])
source=Path(json.loads((ROOT/'build/early-scout-starts-latest.json').read_text())['output'])/'start-01/CIVIL0.SVE'
folder=ROOT/'comparisons'/('native-turn-clock-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
paired_comparison.prepare(folder,[source],turns=10,profile_a='science',profile_b='science')
(folder/'TELEMETRY_LOCAL_ONLY').write_text('Local native-clock A/A validation only; no uploads or training.\n')
command=[str(ROOT/'dist-native-turn-worker/Civ Worker.exe'),'--internal-paired','run',
    '--output',str(folder),'--bot',str(ROOT/'dist-native-turn-clock/Civ Auto Player.exe'),
    '--dosbox',str(package/'dosbox/DOSBox.exe'),'--base-config',str(package/'dosbox-base.conf'),
    '--game-dir',str(package/'game'),'--glyph-template',str(package/'comparison-glyphs.json'),
    '--background-window','--max-seconds','480','--stall-seconds','120']
with (folder/'runner.log').open('w') as log:
    result=subprocess.run(command,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
report=json.loads((folder/'comparison-report.json').read_text())
passed=result.returncode==0 and report['complete'] and report['all_starts_matched'] and report['pairs'][0]['comparable']
rows=[]
for path in sorted(folder.glob('jobs/*/result.json')):
    r=json.loads(path.read_text());s=r['summary'];clock=s.get('game_clock') or {}
    assert r['reason']=='turn_limit' and s['completed_turns']==10 and s['horizon_exact'] is True
    assert s['final_observation_at_boundary'] is True
    assert clock['origin_native_turn']==2 and clock['native_turn']==12 and clock['elapsed_turns']==10
    events=[]
    for p in path.parent.glob('attempt/episodes/*/events.jsonl'):events += [json.loads(line) for line in p.read_text().splitlines()]
    boundary=next(e['sequence'] for e in events if e['type']=='game_clock' and e['elapsed_turns']==10)
    assert not any(e['type']=='input_sent' and e['sequence']>boundary for e in events)
    rows.append(dict(job=path.parent.name,reason=r['reason'],completed_turns=s['completed_turns'],clock=clock,
        old_plan_inputs_cancelled=sum(e['type']=='game_turn_changed_before_input' for e in events),
        horizon_exact=s['horizon_exact'],no_keys_after_boundary=True))
proof=dict(output=str(folder),passed=passed and len(rows)==2,worker_backend='frozen',
           all_starts_matched=report['all_starts_matched'],replicas=rows,training_allowed=False)
(ROOT/'build/native-turn-clock-comparison-latest.json').write_text(json.dumps(proof,indent=2))
print(json.dumps(proof,indent=2));assert proof['passed']
