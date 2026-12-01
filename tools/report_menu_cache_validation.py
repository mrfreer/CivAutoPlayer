"""Read-only result interpretation for the serial menu-cache validation."""
import argparse,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def resolve(path):
    path=Path(path)
    return path if path.is_absolute() else ROOT/path


def input_audit(session):
    fields=('game_assets_sha256','glyphs_sha256','dosbox_sha256','base_config_sha256','profile','variant','slot')
    results=[]
    for pair in session.get('pairs',[])+session.get('holdout_pairs',[]):
        rows=pair['result'];a=resolve(rows['control']['output']);b=resolve(rows['candidate']['output'])
        ca=json.loads((a/'context.json').read_text());cb=json.loads((b/'context.json').read_text())
        mismatches=[key for key in fields if key not in ca or key not in cb or ca[key]!=cb[key]]
        config=lambda p:(p/'dosbox.conf').read_text().split('[autoexec]')[0]
        if config(a)!=config(b):mismatches.append('actual_emulator_configuration')
        sa=json.loads((a/'session.json').read_text())['source_sha256'];sb=json.loads((b/'session.json').read_text())['source_sha256']
        for key in sorted(set(sa)|set(sb)):
            if sa.get(key)!=sb.get(key) or key not in sa:mismatches.append(key)
        results.append(dict(pair=pair['name'],passed=not mismatches,mismatches=mismatches))
    return dict(pairs=results,passed=bool(results) and all(r['passed'] for r in results),
                limits='Checks actual per-run recorded initial input hashes, parser/controller sources and emulator config. '+
                       'Learning during a run is not treated as a new initial dictionary.')


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--root',type=Path);args=ap.parse_args()
    root=resolve(args.root or json.loads((ROOT/'build/menu-cache-validation-latest.json').read_text())['output'])
    s=json.loads((root/'session.json').read_text());p=json.loads((root/'plan.json').read_text())
    audit=input_audit(s);(root/'INPUT_AUDIT.json').write_text(json.dumps(audit,indent=2))
    lines=['# Menu OCR cache validation', '', 'Status: **'+s['phase']+'**.', '',
           'Serial matched starts, alternating control/cache order, three seeds per workload. Detailed profiler disabled. '+
           'Primary timing is the verified loaded state to the exact native-turn horizon. No automatic production promotion.', '',
           'The predeclared practical gate requires all six pairs valid, at least five faster, median saving at least 5%, '+
           'and a positive median in both workloads. Held-out trials run only after that gate passes.', '']
    if s.get('parent_validation'):
        lines += ['Deadline amendment: both arms are rerun from scratch on both held-out saves, '+
                  'with the same seeds and 20-turn horizon and an equal 1,200-second budget per arm. '+
                  'The original control stopped at 18 of 20 turns at its 600-second deadline; '+
                  'that incomplete pair is excluded from speed estimates. No completed unfavorable timing was retried.', '',
                  'Original records: `'+str(resolve(s['parent_validation']))+'`.', '']
        for pair in s.get('excluded_censored_holdouts',[]):
            r=pair['result']
            lines += [f"Excluded {pair['name']}: control {r['control']['turns']} turns, "+
                      f"cache {r['candidate']['turns']} turns; valid={r['valid']}. Retained in session.json.", '']
    if s.get('correctness'):
        c=s['correctness'];o=c['oracle']
        lines+= [f"Correctness: {c['tests']} tests, {c['failures']} failures, {c['errors']} errors; "+
                 f"{o['verified_hits']} cached hits checked against the original scanner, {o['mismatches']} mismatches.", '']
    if s.get('live_oracle'):
        o=s['live_oracle'];stats=o['cache']
        lines += [f"Live oracle: {o['turns']} native turns; {stats.get('verified_hits',0)} hits independently re-read; "+
                  f"{stats.get('mismatches',0)} mismatches, {o['control_errors']} control errors. Excluded from speed estimates.", '']
    lines+=['| Pair | Order | Control active seconds | Cache active seconds | Saving | Valid | Same decisions |',
            '|---|---|---:|---:|---:|---|---|']
    for pair in s.get('pairs',[])+s.get('holdout_pairs',[]):
        r=pair['result'];a=r['control']['active_seconds'];b=r['candidate']['active_seconds']
        val=lambda x:'—' if x is None else f'{x:.2f}'
        saving='—' if r['reduction'] is None else f"{r['reduction']*100:.1f}%"
        lines.append(f"| {pair['name']} | {' → '.join(pair['order'])} | {val(a)} | {val(b)} | {saving} | {r['valid']} | {r['decision_sequences_equal']} |")
    lines+=['']
    if s.get('assessment'):
        a=s['assessment'];median='not available' if a['median_reduction'] is None else f"{a['median_reduction']*100:.1f}%"
        lines += [f"Replication assessment: {a['valid_pairs']} valid pairs, {a['faster_pairs']} faster; median saving {median}. "+
                  f"Practical gate passed: {a['passed_practical_gate']}.", '']
    if audit['pairs']:lines += ['Independent input audit passed: **'+str(audit['passed'])+'** (initial OCR dictionary, game assets, controller/parser source and emulator configuration).', '']
    if s['phase']=='finished':lines += ['Final held-out validation passed: **'+str(bool(s.get('validated',False) and audit['passed']))+'**.', '']
    if s.get('error'):lines += ['Needs attention: `'+s['error']+'`.', '']
    lines += ['A difference in full-game decisions or final metrics is reported rather than hidden. Loaded saves do not '+
              'guarantee deterministic later game RNG or UI timing; the separate per-hit oracle checks OCR semantic equivalence. '+
              'A throughput gain is not evidence of better strategy or victory rate. These are a few saved positions, not all game states.', '',
              'Incomplete horizons, focus pauses, source changes and event gaps over 120 seconds invalidate a pair. '+
              'Resource thresholds, controls and raw episodes remain available in session/plan files and run folders. CPU load is not isolated.', '',
              'Other ideas: emulator boost remains an unfavorable pilot; planning/decoder changes remain low-cost screens; '+
              'inspection budgeting and CPU isolation are not promoted from their offline/microbenchmark evidence. '+
              'The fast controller regression course is included in the full suite. Decision replay remains a separate production-only check. '+
              'This experiment implements a predeclared staged gate; it does not claim the earlier 50/200-turn strategy protocol has run.', '',
              'All records are local; no model training, telemetry uploads or server modifications.']
    (root/'REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(json.dumps(dict(output=str(root),phase=s['phase'],pairs=len(s.get('pairs',[])),
                          active_job=s.get('active_job'),assessment=s.get('assessment'),validated=s.get('validated'),error=s.get('error')),indent=2))


if __name__=='__main__':main()
