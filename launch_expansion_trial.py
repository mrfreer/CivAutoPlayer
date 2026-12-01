"""Launch the prepared, isolated desktop trial once, with existing telemetry enrollment."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
from datetime import datetime, timezone
import paired_comparison as paired


def main():
    workspace=Path(__file__).resolve().parent
    root=workspace/'comparisons/second-city-20261019'
    receipt=root/'launch.json'
    if receipt.exists():raise SystemExit('Already launched; inspect launch.json rather than duplicating games.')
    previous=workspace/'comparisons/paired-aa-desktop-verified-20261019/desktop-session.json'
    if not previous.exists() or json.loads(previous.read_text())['exit_code']!=0:
        raise SystemExit('Previous A/A comparison must finish successfully first.')
    for name,digest in paired.read(root/'controller-manifest.json').items():
        if paired.digest(root/'controller'/name)!=digest:raise SystemExit('Frozen controller changed: '+name)
    bot=root/'bot/Civ Auto Player.exe';bot.parent.mkdir(exist_ok=True)
    shutil.copyfile(workspace/'dist-expansion-trial/Civ Auto Player.exe',bot)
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
        experiment_id=paired.read(root/'plan.json')['experiment_id'],bot_sha256=paired.digest(bot))
    paired.write(receipt,session)
    paired.write(workspace/'build/desktop-comparison-session.json',session)
    print(json.dumps(session,indent=2))


if __name__=='__main__':main()
