"""One disposable BERZERKER trial, bounded to 60 turns / 900 seconds."""
from pathlib import Path
from datetime import datetime, timezone
import hashlib, json, os, shutil, subprocess, sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    binary = ROOT / 'dist-berzerker/Civ Auto Player.exe'
    if not binary.is_file():
        raise SystemExit('Build and audit the BERZERKER candidate first.')
    package = Path(json.loads((ROOT / 'build/worker-package-latest.json').read_text())['folder'])
    folder = ROOT / 'build' / ('berzerker-smoke-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
    folder.mkdir()
    shutil.copytree(package / 'game', folder / 'game')
    glyph = folder / 'appdata/CivAutoPlayer/glyphs.json'
    glyph.parent.mkdir(parents=True)
    shutil.copyfile(package / 'comparison-glyphs.json', glyph)
    (folder / 'TELEMETRY_LOCAL_ONLY').write_text('Local disposable BERZERKER smoke test. No uploads.\n')
    environment = dict(os.environ, LOCALAPPDATA=str(folder / 'appdata'),
                       OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', MKL_NUM_THREADS='1')
    command = [sys.executable, str(ROOT / 'batch.py'), '--output', str(folder / 'trials'),
               '--games', '1', '--max-attempts', '1', '--turns', '60', '--max-hours', '.3',
               '--max-seconds', '900', '--stall-seconds', '120', '--split', 'eval',
               '--seed', '83421', '--difficulty', 'prince', '--bot-profile', 'berzerker',
               '--background-window', '--bot', str(binary),
               '--dosbox', str(package / 'dosbox/DOSBox.exe'),
               '--base-config', str(package / 'dosbox-base.conf'), '--game-dir', str(folder / 'game')]
    report = dict(output=str(folder), bot=str(binary), bot_sha256=hashlib.sha256(binary.read_bytes()).hexdigest(),
                  command=command, profile='berzerker', phase='running', local_only=True)
    receipt = ROOT / 'build/berzerker-smoke-latest.json'
    receipt.write_text(json.dumps(report, indent=2))
    print(str(folder), flush=True)
    with (folder / 'supervisor.log').open('w') as log:
        result = subprocess.run(command, cwd=ROOT, env=environment, stdout=log, stderr=subprocess.STDOUT)
    report.update(phase='finished', exit_code=result.returncode)
    batch_path = folder / 'trials/batch.json'
    if batch_path.exists():
        report['attempts'] = json.loads(batch_path.read_text()).get('attempts', [])
    receipt.write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
    return result.returncode


if __name__ == '__main__':
    sys.exit(main())
