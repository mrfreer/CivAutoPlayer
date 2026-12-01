"""Fast production regression replay; never launches a game or sends input."""
import argparse,hashlib,json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import production


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--corpus',type=Path,default=ROOT/'build/speed-first-pass-20261030/decision-corpus.json')
    ap.add_argument('--output',type=Path,default=ROOT/'build/decision-corpus-replay-latest.json')
    ap.add_argument('--expect-identical',action='store_true')
    args=ap.parse_args();cases=json.loads(args.corpus.read_text());differences=[]
    start=time.perf_counter()
    for c in cases:
        pick=production.choose_by_rules(c['options'],c['context'])
        if pick not in c['options']:raise RuntimeError('Planner selected an unavailable option')
        if pick!=c['recorded']:differences.append(dict(run=c['run'],decision_id=c['decision_id'],recorded=c['recorded'],replayed=pick))
    elapsed=time.perf_counter()-start
    report=dict(cases=len(cases),seconds=elapsed,differences=differences,
                corpus_sha256=hashlib.sha256(args.corpus.read_bytes()).hexdigest(),
                production_sha256=hashlib.sha256((ROOT/'production.py').read_bytes()).hexdigest(),
                limits='Recorded production contexts only; not a test of live movement, combat, UI or speed.')
    args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(report,indent=2))
    print(json.dumps(dict(cases=len(cases),seconds=elapsed,differences=len(differences))))
    if args.expect_identical and differences:raise SystemExit(1)


if __name__=='__main__':main()
