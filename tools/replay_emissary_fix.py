"""Replay the formerly failing B arm; reliability evidence, not ML promotion."""
from pathlib import Path
from datetime import datetime,timezone
import json,subprocess,sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import paired_comparison as paired
from batch import set_awake
old=ROOT/'comparisons/learned-defense-priority-20261027T192609Z'
source=old/'map-01/starts/start-01/CIVIL0.SVE'
package=Path(json.loads((ROOT/'build/worker-package-latest.json').read_text())['folder'])
root=ROOT/'comparisons'/('emissary-progress-replay-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
plan=paired.prepare(root,[source],turns=20,profile_a='science',profile_b='science',variant_b='learned_defense_priority')
plan['jobs']=[j for j in plan['jobs'] if j['replica']=='B'];plan['kind']='diagnostic_replay';paired.write(root/'plan.json',plan)
model=root/'model.json';model.write_bytes((old/'model.json').read_bytes())
(root/'TELEMETRY_LOCAL_ONLY').write_text('Local bounded emissary reliability replay. Not training or strategy evidence.\n')
(root/'PROTOCOL.md').write_text('Replay the exact saved position, paired bot seed 9001, Science profile, learned-priority B rule and frozen model from the prior run that stopped at native turn 208 / elapsed 8 with a Zulu emissary after an Egyptian conversation. Only the emissary/input-progress repair and packaging support changed. Run to 20 native ticks. This single-arm replay validates reliability, not a learned-policy benefit. Require multiple prompt transitions and progress beyond elapsed 8, with no emissary_stalled or semantic Enter-loop stop.\n')
binary=ROOT/'dist-emissary-progress/Civ Auto Player.exe'
receipt=dict(output=str(root),phase='running',bot_sha256=paired.digest(binary),model_sha256=paired.digest(model),previous_stop_elapsed=8,turns=20)
paired.write(ROOT/'build/emissary-progress-replay-latest.json',receipt)
command=[sys.executable,str(ROOT/'paired_comparison.py'),'run','--output',str(root),'--bot',str(binary),
    '--dosbox',str(package/'dosbox/DOSBox.exe'),'--base-config',str(package/'dosbox-base.conf'),'--game-dir',str(package/'game'),
    '--glyph-template',str(old/'map-01/frozen-glyphs.json'),'--defense-model',str(model),'--background-window','--max-seconds','1800','--stall-seconds','300']
try:
    set_awake(True)
    with (root/'runner.log').open('w') as log:process=subprocess.run(command,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
finally:set_awake(False)
result=json.loads((root/'jobs/start-01-B/result.json').read_text())
path=next((root/'jobs/start-01-B/attempt/episodes').glob('*/events.jsonl'));events=[json.loads(line) for line in path.read_text().splitlines()]
prompts=[e for e in events if e['type']=='emissary_prompt_input'];summary=result['summary']
receipt.update(phase='finished',exit_code=process.returncode,reason=result['reason'],completed_turns=summary.get('completed_turns'),clock=summary.get('game_clock'),
    prompt_inputs=len(prompts),verified_prompt_transitions=sum(e['prompt_advanced'] for e in prompts),distinct_invitations=len({e['signature'] for e in prompts}),
    crossed_previous_failure=summary.get('completed_turns',0)>8,semantic_enter_stops=sum(e['type']=='input_retry_stalled' for e in events),
    passed=result['reason']=='turn_limit' and summary.get('horizon_exact') is True and sum(e['prompt_advanced'] for e in prompts)>=3)
paired.write(ROOT/'build/emissary-progress-replay-latest.json',receipt);print(json.dumps(receipt,indent=2));assert receipt['passed']
