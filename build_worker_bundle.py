"""Build a credential-free, manifest-checked Windows worker ZIP."""
import hashlib
import json
from pathlib import Path
import shutil
import tarfile
from datetime import datetime,timezone
import zipfile

ROOT=Path(__file__).resolve().parent


def copy_game_files(source_folder,destination):
    """ERROR.TXT is the game's message resource, not a generated error log."""
    for source in Path(source_folder).iterdir():
        if not source.is_file():continue
        if source.suffix.upper() in ('.SVE','.MAP','.DTA') or source.name.upper()=='CHKLIST.CPS':continue
        shutil.copy2(source,Path(destination)/source.name)


def build(bot=None):
    version=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    folder=ROOT/'build'/('worker-package-'+version)/'CivAutoPlayer'
    folder.mkdir(parents=True)
    shutil.copy2(ROOT/'build/worker-bin/Civ Worker.exe',folder/'Civ Worker.exe')
    shutil.copy2(Path(bot) if bot else ROOT/'dist-maintenance/Civ Auto Player.exe',folder/'Civ Auto Player.exe')
    starts=folder/'comparison-starts';starts.mkdir()
    for index in range(1,4):
        source=ROOT/'build/paired-aa-isolated-20261019/starts'/f'start-{index:02d}'
        target=starts/source.name;target.mkdir()
        for name in ('CIVIL0.SVE','CIVIL0.MAP'):shutil.copy2(source/name,target/name)
    shutil.copy2(ROOT/'glyphs.json',folder/'comparison-glyphs.json')
    game=folder/'game';game.mkdir()
    copy_game_files(Path(r'C:\Users\David\Downloads\CIVILIZATION'),game)
    messages=(game/'ERROR.TXT').read_bytes()
    if b'*NOWATER' not in messages or b'*NOIRR' not in messages:
        raise ValueError('Required game error-message resource is missing or invalid')
    emulator=folder/'dosbox';emulator.mkdir()
    original=Path(r'C:\Program Files (x86)\DOSBox-0.74-3')
    for name in ('DOSBox.exe','SDL.dll','SDL_net.dll','DOSBox 0.74-3 Manual.txt'):
        shutil.copy2(original/name,emulator/name)
    shutil.copytree(original/'Documentation',emulator/'Documentation')
    sources=folder/'third-party-sources';sources.mkdir()
    for name in ('dosbox-0.74-3.tar.gz','SDL-1.2.15.tar.gz','SDL_net-1.2.8.tar.gz'):
        source=ROOT/'build/third-party'/name
        with tarfile.open(source,'r:gz') as archive:
            if not archive.getmembers():raise ValueError('Empty source archive')
        shutil.copy2(source,sources/name)
    (folder/'dosbox-base.conf').write_text('''[sdl]
fullscreen=false
output=surface
autolock=false
priority=normal,normal
[dosbox]
machine=svga_s3
memsize=16
[render]
aspect=false
scaler=normal2x
[cpu]
core=auto
cputype=auto
cycles=fixed 10000
[mixer]
nosound=true
[midi]
mpu401=none
[sblaster]
sbtype=none
[gus]
gus=false
[speaker]
pcspeaker=false
tandy=off
disney=false
[joystick]
joysticktype=none
[serial]
serial1=disabled
serial2=disabled
[dos]
xms=true
ems=true
umb=true
[ipx]
ipx=false
[autoexec]
''',encoding='utf-8')
    (folder/'Start Workers.cmd').write_text('@echo off\ncd /d "%~dp0"\n"%~dp0Civ Worker.exe"\npause\n')
    (folder/'Stop Workers.cmd').write_text('@echo off\ncd /d "%~dp0"\n"%~dp0Civ Worker.exe" --stop\npause\n')
    (folder/'Run Controlled Comparison.cmd').write_text('@echo off\ncd /d "%~dp0"\n"%~dp0Civ Worker.exe" --comparison --choose-comparison\npause\n')
    (folder/'Start Science Bot.cmd').write_text('@echo off\ncd /d "%~dp0"\n"%~dp0Civ Worker.exe" --profile science\npause\n')
    (folder/'Start Surprise Attack Bot.cmd').write_text('@echo off\ncd /d "%~dp0"\n"%~dp0Civ Worker.exe" --profile surprise-attack\npause\n')
    shutil.copy2(ROOT/'WORKER_PACKAGE_README.txt',folder/'READ ME FIRST.txt')
    # Sources for our worker and collector client aid reproducibility; no credentials/config copied.
    code=folder/'worker-source';code.mkdir()
    for name in ('worker_agent.py','batch.py','winio.py','telemetry_uploader.py','paired_comparison.py','expansion_trial.py','scout_trial.py','monarchy_trial.py','turn_accounting.py','outcomes.py','research_budget.py','village_trial.py','defense_trial.py','learned_defense.py','learned_defense_data.py','city_danger_data.py','experiments.py'):
        shutil.copy2(ROOT/name,code/name)
    notices=folder/'licenses';notices.mkdir()
    import sys
    import importlib.metadata
    python_license=Path(sys.base_prefix)/'LICENSE.txt'
    if python_license.exists():shutil.copy2(python_license,notices/'Python-LICENSE.txt')
    for package in ('numpy','pillow','pyinstaller'):
        dist=importlib.metadata.distribution(package)
        for item in dist.files or ():
            if 'license' not in item.name.lower() and 'copying' not in item.name.lower():continue
            if not any(part.endswith('.dist-info') for part in item.parts):continue
            source=Path(dist.locate_file(item))
            if source.is_file():
                destination=notices/package/Path(*item.parts[1:])
                destination.parent.mkdir(parents=True,exist_ok=True)
                shutil.copy2(source,destination)
    manifest=dict(version=version,server='https://167.99.233.125',profiles=['army-aggressive','builder','balanced','science','surprise-attack'],
                  comparison=dict(kind='saved_start',default='aa_smoke',profile_comparisons=True,starts=3,replicas=2,turns=10),
                  sha256={p.relative_to(folder).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
                          for p in sorted(folder.rglob('*')) if p.is_file()})
    (folder/'package-manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    target=ROOT/'build'/('CivAutoPlayer-Windows-'+version+'.zip')
    with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
        for p in sorted(folder.rglob('*')):
            if p.is_file():archive.write(p,p.relative_to(folder.parent))
    digest=hashlib.sha256(target.read_bytes()).hexdigest()
    receipt=dict(version=version,folder=str(folder),archive=str(target),sha256=digest,bytes=target.stat().st_size)
    (ROOT/'build/worker-package-latest.json').write_text(json.dumps(receipt,indent=2))
    print(json.dumps(receipt))


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bot',type=Path,help='explicit audited bot candidate; default is maintenance build')
    build(parser.parse_args().bot)
