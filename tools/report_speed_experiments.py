"""Summarize sequential speed screens without overstating validation."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def read(path):return json.loads(path.read_text())


def live_row(path):
    r=read(path);root=Path(r['output'])
    if r.get('phase')!='finished':return dict(output=str(root),phase=r['phase'])
    stream=next(root.glob('episodes/*/events.jsonl'))
    start=None
    for line in stream.open(encoding='utf-8'):
        try:e=json.loads(line)
        except ValueError:continue
        if e['type']=='comparison_start_verified':start=e;break
    return dict(output=str(root),phase=r['phase'],passed=r.get('passed'),
                completed_turns=r.get('completed_turns'),control_errors=r.get('control_errors'),
                wall_seconds=r['timing']['accounted_seconds'],
                post_start_seconds=sum(sum(v.values()) for k,v in r['timing']['phases'].items() if k!='startup'),
                play_categories=r['timing']['phases'].get('play',{}),
                start_fingerprint=start['state_sha256'] if start else None,
                cache_counts=r.get('cache_counts'),end_turn_cache_counts=r.get('end_turn_cache_counts'),
                menu_rows_cache_counts=r.get('menu_rows_cache_counts'))


def main():
    baselines={p:live_row(ROOT/f'build/timing-baseline-{p}-latest.json') for p in ('early','late')}
    matrix={}
    for position in ('early','late'):
        arms={}
        for arm in ('control','cache','fullcache','rowscache'):
            p=ROOT/f'build/panel-cache-{arm}-{position}-latest.json'
            if p.exists():arms[arm]=live_row(p)
        matrix[position]=arms
        if all(a in arms and arms[a]['phase']=='finished' for a in ('control','cache')):
            assert arms['control']['start_fingerprint']==arms['cache']['start_fingerprint']
            assert arms['control']['start_fingerprint'] is not None
            matrix[position]['starts_match']=True
            matrix[position]['wall_ratio_cache_over_control']=arms['cache']['wall_seconds']/arms['control']['wall_seconds']
            matrix[position]['post_start_ratio_cache_over_control']=arms['cache']['post_start_seconds']/arms['control']['post_start_seconds']
        if all(a in arms and arms[a]['phase']=='finished' for a in ('control','fullcache')):
            assert arms['control']['start_fingerprint']==arms['fullcache']['start_fingerprint']
            assert arms['control']['start_fingerprint'] is not None
            matrix[position]['fullcache_starts_match']=True
            matrix[position]['wall_ratio_fullcache_over_control']=arms['fullcache']['wall_seconds']/arms['control']['wall_seconds']
            matrix[position]['post_start_ratio_fullcache_over_control']=arms['fullcache']['post_start_seconds']/arms['control']['post_start_seconds']
        if all(a in arms and arms[a]['phase']=='finished' for a in ('control','rowscache')):
            assert arms['control']['start_fingerprint']==arms['rowscache']['start_fingerprint']
            assert arms['control']['start_fingerprint'] is not None
            matrix[position]['rowscache_starts_match']=True
            matrix[position]['wall_ratio_rowscache_over_control']=arms['rowscache']['wall_seconds']/arms['control']['wall_seconds']
            matrix[position]['post_start_ratio_rowscache_over_control']=arms['rowscache']['post_start_seconds']/arms['control']['post_start_seconds']
    report=dict(baselines=baselines,emulator_pilot=read(ROOT/'build/enemy-cycles-pilot-results.json'),
                screens=read(ROOT/'build/speed-first-pass-20261030/results.json'),ocr_live_pilots=matrix,
                limits='Initial sequential screens at differing validation levels. '
                       'Experiments 4 and 10 are an analytical screen and prepared protocol, not live trials. '
                       'Single live pairs do not establish reliable end-to-end effects. No production optimization has been promoted.')
    (ROOT/'build/speed-experiments-summary-20261030.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(matrix,indent=2))


if __name__=='__main__':main()
