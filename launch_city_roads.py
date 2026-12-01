"""Launch the frozen road-policy pilot or main matched comparison once."""
import argparse
from datetime import datetime,timezone
from pathlib import Path
import json
import shutil
import subprocess
import sys
import paired_comparison as p


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--smoke',action='store_true');args=ap.parse_args()
    workspace=Path(__file__).resolve().parent
    root=workspace/'comparisons'/('early-roads-smoke-20261019' if args.smoke else 'early-roads-20261019')
    if (root/'launch.json').exists():raise SystemExit('Already launched; preserve results rather than duplicate this experiment.')
    latest=workspace/'build/desktop-comparison-session.json'
    if latest.exists():
        old=Path(p.read(latest)['output']).resolve()
        if not old.is_relative_to(workspace/'comparisons'):raise SystemExit('Unexpected previous session path')
        if not (old/'desktop-session.json').exists():raise SystemExit('A previous desktop comparison is still running.')
    if not args.smoke:
        smoke=p.read(workspace/'comparisons/early-roads-smoke-20261019/comparison-report.json')
        if not smoke['complete'] or not all(pair['comparable'] for pair in smoke['pairs']):
            raise SystemExit('The smoke comparison must complete with matching starts first.')
    for name,digest in p.read(root/'controller-manifest.json').items():
        if p.digest(root/'controller'/name)!=digest:raise SystemExit('Frozen source changed: '+name)
    bot=root/'bot/Civ Auto Player.exe';bot.parent.mkdir(exist_ok=True)
    shutil.copyfile(workspace/'dist-roads/Civ Auto Player.exe',bot)
    command=[sys.executable,str(root/'controller/desktop_comparison.py'),
        '--output',str(root),'--bot',str(bot),
        '--dosbox',r'C:\Program Files (x86)\DOSBox-0.74-3\DOSBox.exe',
        '--base-config',str(Path.home()/'AppData/Local/DOSBox/dosbox-0.74-3.conf'),
        '--game-dir',str(Path.home()/'Downloads/CIVILIZATION'),
        '--credential',str(workspace/'telemetry/desktop-paired-credential.json'),
        '--glyph-template',str(workspace/'comparisons/paired-aa-desktop-verified-20261019/frozen-glyphs.json'),
        '--max-seconds','3600']
    with (root/'supervisor.log').open('w') as log:
        child=subprocess.Popen(command,cwd=workspace,stdout=log,stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW)
    session=dict(output=str(root),pid=child.pid,started=datetime.now(timezone.utc).isoformat(),
        experiment_id=p.read(root/'plan.json')['experiment_id'],bot_sha256=p.digest(bot))
    p.write(root/'launch.json',session);p.write(latest,session)
    print(json.dumps(session,indent=2))


if __name__=='__main__':main()
