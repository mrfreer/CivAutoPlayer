"""Verify the frozen shadow build and write a candid first ML-defense report."""
from pathlib import Path
import hashlib,json,marshal,re,types,sys
from PyInstaller.archive.readers import CArchiveReader
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import city_danger_model

receipt=json.loads((ROOT/'build/learned-defense-latest.json').read_text());folder=Path(receipt['output'])
pilot=json.loads((ROOT/'build/learned-defense-shadow-latest.json').read_text());assert pilot['phase']=='finished' and pilot['passed']
assert pilot['model_sha256']==receipt['model_sha256']
text=(ROOT/'build/learned-defense-full-tests.log').read_text();assert re.search(r'\nOK\s',text) and 'FAILED (' not in text
tests=int(re.search(r'Ran (\d+) tests',text).group(1));assert '37/37 passed' in (ROOT/'build/learned-defense-screen-audit.log').read_text()
binary=ROOT/'dist-learned-defense-shadow/Civ Auto Player.exe'
assert hashlib.sha256(binary.read_bytes()).hexdigest()==pilot['bot_sha256']
archive=CArchiveReader(str(binary));pyz=archive.open_embedded_archive(next(n for n in archive.toc if n.startswith('PYZ')))
fields=('co_code','co_names','co_varnames','co_argcount','co_posonlyargcount','co_kwonlyargcount','co_flags','co_stacksize','co_freevars','co_cellvars','co_exceptiontable')
def same(a,b):
    if isinstance(a,types.CodeType):
        return isinstance(b,types.CodeType) and all(getattr(a,k)==getattr(b,k) for k in fields) and len(a.co_consts)==len(b.co_consts) and all(same(x,y) for x,y in zip(a.co_consts,b.co_consts))
    return type(a)==type(b) and a==b
source=folder/'audited-source';source.mkdir(exist_ok=True);checks={}
for name in ('civbot','learned_defense','learned_defense_data','city_danger_data','experiments','turn_accounting','city_security'):
    raw=(ROOT/(name+'.py')).read_bytes();(source/(name+'.py')).write_bytes(raw)
    frozen=marshal.loads(archive.extract(name)) if name=='civbot' else pyz.extract(name)
    checks[name]=same(compile(raw,name+'.py','exec'),frozen)
assert all(checks.values())
for name in ('city_danger_model.py','tools/prepare_learned_defense.py','tools/evaluate_learned_defense.py','tools/run_learned_defense_shadow.py'):
    target=source/Path(name).name;target.write_bytes((ROOT/name).read_bytes())
model=json.loads((folder/'model.json').read_text());errors=[]
for path in Path(pilot['output']).glob('shadow/attempt/episodes/*/events.jsonl'):
    for line in path.read_text().splitlines():
        e=json.loads(line)
        if e['type']=='learned_defense_shadow':
            for p in e['predictions']:
                if p['available']:errors.append(abs(p['score']-city_danger_model.predict(model,p['features'])))
assert errors and max(errors)<1e-12
batch=json.loads((ROOT/'build/stopped-defense-batch-analysis.json').read_text())
e=json.loads((folder/'fresh-evaluation.json').read_text());m=e['current_batch'];b=m['three_square_comparison']['rule'];old=e['previous_model_current_batch']
audit=dict(passed=True,regression_tests=tests,screens='37/37',frozen_source_matches=checks,
    runtime_numpy_max_difference=max(errors),shadow_only=True,model_sha256=receipt['model_sha256'],bot_sha256=pilot['bot_sha256'])
(folder/'runtime-audit.json').write_text(json.dumps(audit,indent=2));receipt.update(pilot=pilot,audit=str(folder/'runtime-audit.json'),stable_release_promoted=False)
(ROOT/'build/learned-defense-latest.json').write_text(json.dumps(receipt,indent=2))
lead=[max(row['alert_lead_turns']) for row in e['capture_events'] if row['alert_lead_turns']]
report=f'''# First learned city-defense experiment — October 27, 2026

The ten-worker desktop batch was stopped cleanly at the user's request. The server bot and live website were left running. A frozen logistic risk model was trained, evaluated on heldout recordings, and exercised in a bounded real-game shadow pilot. It predicts confirmed city capture; it does not change production, purchases, garrisons or reinforcement orders yet.

## What the stopped batch showed

- {len(batch['runs'])} attempts; {batch['completed_native_turns']} completed native turns in total. Longest attempt: {batch['longest']} turns. Largest observed empire: {batch['max_cities']} cities.
- 12 confirmed defeats, 27 technical stops, and 10 user-stopped/censored games. Technical stops: 21 emissary stalls, five unstable unit selections, one production stall. These are not 27 additional defeats.
- One decoded city capture: Berlin, 500 AD, Surprise Attack. Seven decoded city losses, concentrated in three games. Some losses followed observations with two or three Phalanxes; garrison count alone is insufficient.
- Three campaign attack-order events, 29 reinforcement-arrival records, four verified production purchases (not necessarily deployed units), and 57 road-completion records. Event counts are not automatically distinct campaigns, roads or units.
- Detailed run inventory and city-loss table: `DESKTOP_DEFENSE_BATCH_20261027.md` and `build/stopped-defense-batch-analysis.json`.

## Training and evaluation

The model uses the established 21 tactical/own-empire features and training-only normalization, game balancing and class balancing. Weights are fitted from labeled observations. The alert threshold is selected only on historical validation games. It is a ranking score threshold, not a calibrated capture probability.

The new label builder uses actual native ticks when available, and reconstructs historical ticks from the decoded in-memory game year using the verified Civ calendar. Missing ticks remain missing; incomplete ten-tick windows and ambiguous disappearances are censored. No historical recording is edited. Historical reconstructed clocks are distinguished from directly recorded counters.

Frozen partition: {e['train_games']} historical training games, {e['validation_games']} historical validation games, {e['test_games']} heldout games. Previous test/validation reservations are preserved. All 49 attempts in the stopped batch remain evaluation-only; 48 have usable complete tactical windows. The batch did not train the model or select its threshold. The complete rebuilt tactical dataset has 240,493 city/tick windows and 271 distinct capture events, spread across all partitions.

On the stopped batch's {m['rows']:,} usable city/tick windows:

| Measure | Frozen learned model | Nearby-enemy alert proxy |
| --- | ---: | ---: |
| Captured-city events warned about | {m['events_alerted']}/{m['capture_events']} | {e['baseline_events_alerted']}/{m['capture_events']} |
| Positive city/tick windows warned about | {m['tp']}/{m['positive_windows']} | {b['tp']}/{m['positive_windows']} |
| False-alarm city/tick windows | {m['fp']} | {b['fp']} |
| Precision among alert windows | {m['precision']:.1%} | {b['precision']:.1%} |
| False-alarm share of safe windows | {m['false_positive_rate']:.2%} | {b['false_positive_rate']:.2%} |

All five detected capture events had an alert ten game ticks beforehand. The baseline proxy is simply a hostile attacker within three squares; it does not reproduce the whole existing defense controller. Adjacent windows overlap and the seven events come from only three games. Do not treat 14,690 rows as independent trials or the scores as probabilities. Confirmed captures are a subset of city losses: razed cities and unexplained disappearances are censored, not positive captures or safe examples. This model does not cover every way a city or civilization can be lost; verified destruction labels are a future extension.

The previous October 18 tactical model also warned about {old['events_alerted']}/{old['capture_events']} losses, with {old['fp']} false-positive windows. Retraining therefore has not established a meaningful predictive improvement over the old model. The new contribution is consistent game-tick labels, a reproducible current evaluation, and a real runtime integration. The learned model is selective and misses two events the proxy caught. It must not replace existing emergency checks.

## Live integration

New optional CLI: `--defense-model PATH`. The frozen trial executable is `dist-learned-defense-shadow/Civ Auto Player.exe`. Existing stable desktop/worker packages and the server have not been promoted or replaced.

The model is validated and loaded once. Each canonical native-tick observation records city scores, feature values, alert flags, threshold, model SHA, tick and mode. Missing tactical data is unavailable, not an invented zero-enemy observation. Scores are deduplicated per native tick. The metadata and every prediction explicitly state `changes_game_actions: false`; there is no game-input path in the advisor.

One ordinary saved start ran {pilot['elapsed_turns']} completed native ticks (2 → 32) through the frozen executable. It recorded {pilot['shadow_events']} shadow observations including both endpoints, {pilot['cities_scored']} city scores, {pilot['alerts']} alerts and zero inference-unavailable events. This quiet early-game test validates integration; it does not validate threat detection or survival gains. It stopped at its exact boundary and is not left running. Positive threat-detection evidence comes from the heldout recordings above.

Validation: {tests} regression tests, 37/37 screen fixtures, frozen-source bytecode checks, pinned model/executable hashes and runtime-versus-NumPy score parity (maximum difference {max(errors):.3g}). Everything remains local; no uploads or automatic training loop were enabled.

## Next controlled step

Use the score to prioritize a limited pool of genuinely spare defenders among cities already eligible for reinforcement. Retain existing emergency rules, donor garrison minimums, project protections, recent-capture defense and unit identity checks. Compare that priority rule against the current ordering on matching saved starts containing real threats and spare defenders. Primary outcomes: city retention and reinforcement arrival; secondary costs: expansion, research and spending. Keep evaluation starts separate from training and report technical stops independently.

Model directory: `{folder}`. Model SHA: `{receipt['model_sha256']}`. Live pilot: `{pilot['output']}`. Receipt: `build/learned-defense-latest.json`.
'''
(ROOT/'LEARNED_CITY_DEFENSE_20261027.md').write_text(report,encoding='utf-8')
print(json.dumps(dict(passed=True,tests=tests,shadow_events=pilot['shadow_events'],captured_city_events_warned=m['events_alerted'],capture_events=m['capture_events'],mode='shadow',report='LEARNED_CITY_DEFENSE_20261027.md')))
