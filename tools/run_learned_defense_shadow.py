"""Short, native-clock game integration test for frozen ML shadow scoring."""
from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,os,shutil,subprocess,sys
from types import SimpleNamespace
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import batch,paired_comparison as paired

modelroot=Path(json.loads((ROOT/'build/learned-defense-latest.json').read_text())['output'])
package=Path(json.loads((ROOT/'build/worker-package-latest.json').read_text())['folder'])
source=Path(json.loads((ROOT/'build/early-scout-starts-latest.json').read_text())['output'])/'start-01/CIVIL0.SVE'
root=ROOT/'comparisons'/('learned-defense-shadow-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
plan=paired.prepare(root,[source],turns=30,profile_a='science',profile_b='science')
(root/'TELEMETRY_LOCAL_ONLY').write_text('Local ML shadow integration; no uploads, training or action-policy claim.\n')
binary=ROOT/'dist-learned-defense-shadow/Civ Auto Player.exe'
model=root/'model.json';shutil.copyfile(modelroot/'model.json',model)
folder=root/'shadow';game=folder/'game';shutil.copytree(package/'game',game)
for ext in ('SVE','MAP'):shutil.copyfile(source.with_suffix('.'+ext),game/('CIVIL0.'+ext))
appdata=folder/'appdata';glyph=appdata/'CivAutoPlayer/glyphs.json';glyph.parent.mkdir(parents=True);shutil.copyfile(package/'comparison-glyphs.json',glyph)
context=dict(experiment_id=plan['experiment_id'],start_id='start-01',replica='shadow',kind='shadow_integration',
    bot_seed=42,profile='science',city_roads='early',variant='control',
    save_sha256=paired.digest(game/'CIVIL0.SVE'),map_sha256=paired.digest(game/'CIVIL0.MAP'),
    bot_sha256=paired.digest(binary),glyphs_sha256=paired.digest(glyph),appdata=str(appdata),slot=0,game_dir=str(game))
paired.write(folder/'context.json',context)
# Use the existing supervised runner and watchdog, passing only the explicit
# frozen model option via the normal comparison command construction.
original=batch.subprocess.Popen
def launch(command,*args,**kwargs):
    if isinstance(command,list) and command and str(command[0])==str(binary):command=command+['--defense-model',str(model)]
    return original(command,*args,**kwargs)
settings=SimpleNamespace(base_config=package/'dosbox-base.conf',background_window=True,game_dir=game,
    stop=root/'STOP',dosbox=package/'dosbox/DOSBox.exe',bot=binary,turns=30,brain=None,brain_cpu=False,
    production_memory=None,city_roads='early',split='eval',seed=42,bot_profile='science',difficulty='prince',
    comparison_context=folder/'context.json',bot_environment=dict(LOCALAPPDATA=str(appdata),OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1'),
    batch_deadline=float('inf'),stall_seconds=180,max_seconds=900)
paired.write(root/'PROTOCOL.json',dict(mode='shadow',native_turns=30,model_sha256=paired.digest(model),bot_sha256=paired.digest(binary),
    start_sha256=paired.digest(source),controls_game_actions=False,training_allowed=False))
paired.write(ROOT/'build/learned-defense-shadow-latest.json',dict(output=str(root),phase='running'))
try:
    batch.set_awake(True);batch.subprocess.Popen=launch
    result=batch.run_attempt(settings,folder/'attempt',1);paired.write(root/'result.json',result)
finally:batch.subprocess.Popen=original;batch.set_awake(False)
paths=list((folder/'attempt/episodes').glob('*/events.jsonl'));assert len(paths)==1
events=[json.loads(line) for line in paths[0].read_text().splitlines()]
scores=[e for e in events if e['type']=='learned_defense_shadow']
summary=result['summary'];clock=summary.get('game_clock',{})
proof=dict(output=str(root),phase='finished',passed=result['reason']=='turn_limit' and summary.get('horizon_exact') is True,
    reason=result['reason'],elapsed_turns=summary.get('completed_turns'),clock=clock,shadow_events=len(scores),
    cities_scored=sum(len(e['predictions']) for e in scores),alerts=sum(p.get('alert',False) for e in scores for p in e['predictions']),
    unique_native_ticks=len({e['native_turn'] for e in scores}),no_action_changes=all(e['changes_game_actions'] is False for e in scores),
    model_sha256=paired.digest(model),bot_sha256=paired.digest(binary),unavailable_events=sum(e['type']=='learned_defense_unavailable' for e in events))
proof['passed'] &= len(scores)==31 and proof['unique_native_ticks']==31 and proof['no_action_changes'] and proof['unavailable_events']==0
paired.write(ROOT/'build/learned-defense-shadow-latest.json',proof);print(json.dumps(proof,indent=2));assert proof['passed']
