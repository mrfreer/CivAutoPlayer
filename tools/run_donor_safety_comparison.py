"""Frozen, local donor-safety A/B experiment with learned ranking off."""
from pathlib import Path
from datetime import datetime,timezone
import json,subprocess,sys,time
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import paired_comparison as paired
import batch
starts=json.loads((ROOT/'build/defense-priority-starts-latest.json').read_text())
row=starts['starts'][0];source=Path(row['saved'])
assert paired.digest(source)==row['saved_sha256']
package=Path(json.loads((ROOT/'build/emissary-progress-candidate.json').read_text())['folder'])
root=ROOT/'comparisons'/('donor-safety-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'));root.mkdir()
binary=ROOT/'dist-donor-safety-trial/Civ Auto Player.exe'
(root/'START_PREPARATION.json').write_text(json.dumps(starts,indent=2))
(root/'PROTOCOL.md').write_text('Hypothesis: preserving a routine reinforcement donor against approaching field strength improves initial-city retention. A: current rules. B: same routine reinforcement targets and static donor minimums; after selecting a target, withhold the outgoing defender for this turn if hostile land combat units within six wrapped-map squares have aggregate attack strength exceeding the remaining dedicated guards\' defense strength. Reuse existing 1.5 veteran / 1.5 fortified-defense multipliers. Do not count fortified/sentry units inside foreign cities, peaceful civilizations, naval units or aircraft. No credit for walls/terrain and no actual path/arrival forecast: this is a conservative proxy, not combat odds. Keep held units awake with Wait and reconsider each turn. Unknown donor state holds only in B and is logged. A records the same advice without acting on it. Apply only to new routine weak-city reinforcement departures, not campaign/scout/capture-security routing or committed journeys. Existing capture defense, emergency production, purchases, research, exploration and diplomacy stay shared; the verified emissary fix is in both arms. No defense model is loaded and learned destination ranking is off in both arms. Two A/B pairs, one verified threatened-city saved position, paired bot seeds 9001 and 10001, A/B and B/A execution order, two workers, 30 exact native ticks per game. Repeats share a saved game RNG state and are not independent maps. Primary endpoints: initial cities retained, Coventry retained, ownership transfers/disappearances. Secondary: hold decisions, reinforcement arrivals, population/technology/gold, harm to receiving cities and technical failures. Prior preparation awakened one real spare Phalanx via normal UI; initial state, resources and enemies are identical between arms. No RAM edits, uploads, training or automatic stable-policy promotion.\n')
children=[]
try:
    batch.set_awake(True)
    for index in (1,2):
        folder=root/f'pair-{index:02d}'
        plan=paired.prepare(folder,[source],turns=30,profile_a='science',profile_b='science',variant_b='donor_safety')
        if index==2:
            plan['jobs'].reverse()
            for job in plan['jobs']:job['seed']+=1000
            paired.write(folder/'plan.json',plan)
        (folder/'TELEMETRY_LOCAL_ONLY').write_text('Local donor-safety saved-position experiment; no uploads or training.\n')
        command=[sys.executable,str(ROOT/'paired_comparison.py'),'run','--output',str(folder),'--bot',str(binary),
            '--dosbox',str(package/'dosbox/DOSBox.exe'),'--base-config',str(package/'dosbox-base.conf'),'--game-dir',str(package/'game'),
            '--glyph-template',str(package/'comparison-glyphs.json'),'--background-window','--max-seconds','2700','--stall-seconds','300']
        log=(folder/'runner.log').open('w');child=subprocess.Popen(command,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
        children.append((child,log,folder))
    receipt=dict(output=str(root),phase='running',bot=str(binary),bot_sha256=paired.digest(binary),source_save_sha256=paired.digest(source),
        pids=[c.pid for c,_,_ in children],workers=2,replicas=4,starting_positions=1,native_turns=30,profile='science',
        local_only=True,learned_destination_ranking=False,defense_model_loaded=False)
    paired.write(ROOT/'build/donor-safety-comparison-latest.json',receipt);print(json.dumps(receipt),flush=True)
    while any(c.poll() is None for c,_,_ in children):time.sleep(2)
    receipt.update(phase='finished',exit_codes=[c.returncode for c,_,_ in children],reports=[json.loads((p/'comparison-report.json').read_text()) for _,_,p in children])
    receipt['complete']=all(r['complete'] for r in receipt['reports']);receipt['starts_matched']=all(r['all_starts_matched'] for r in receipt['reports'])
    paired.write(ROOT/'build/donor-safety-comparison-latest.json',receipt)
    print(json.dumps(dict(complete=receipt['complete'],starts_matched=receipt['starts_matched'],exit_codes=receipt['exit_codes'])),flush=True)
finally:
    for child,log,folder in children:
        if child.poll() is None:
            (folder/'STOP').touch()
            try:child.wait(timeout=30)
            except subprocess.TimeoutExpired:child.terminate()
        log.close()
    batch.set_awake(False)
