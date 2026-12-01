"""Launch an isolated, bounded mixed-personality desktop soak test."""
import ctypes
from datetime import datetime,timedelta,timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
from telemetry_uploader import post,read
from worker_agent import check


class Memory(ctypes.Structure):
    _fields_=[('length',ctypes.c_ulong),('load',ctypes.c_ulong)]+[
        (name,ctypes.c_ulonglong) for name in
        ('total_phys','avail_phys','total_page','avail_page','total_virtual','avail_virtual','extended')]


def main():
    workspace=Path(__file__).resolve().parent
    latest=workspace/'build/desktop-12hour-session.json'
    if latest.exists():
        previous=read(latest)
        kernel=ctypes.WinDLL('kernel32',use_last_error=True)
        kernel.OpenProcess.restype=ctypes.c_void_p
        handle=kernel.OpenProcess(0x1000,False,previous['pid'])
        if handle:
            code=ctypes.c_ulong()
            try:
                kernel.GetExitCodeProcess(ctypes.c_void_p(handle),ctypes.byref(code))
                if code.value==259:raise SystemExit('A recorded 12-hour controller is still running.')
            finally:kernel.CloseHandle(ctypes.c_void_p(handle))
    memory=Memory();memory.length=ctypes.sizeof(memory)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(memory)):
        raise SystemExit('Cannot measure memory headroom')
    if memory.avail_phys<1500*1024*1024 or memory.avail_page<3*1024**3:
        raise SystemExit('Insufficient memory headroom for four workers; nothing launched.')
    release=read(workspace/'build/worker-package-latest.json')
    source=Path(release['folder']);manifest=check(source)
    if manifest['version']!='20261019T214009Z':raise SystemExit('Review the intended release before launching')
    stamp=datetime.now().strftime('%Y%m%d-%H%M%S')
    root=workspace/'batches'/('desktop-12hour-'+stamp)
    package=root/'CivAutoPlayer';root.mkdir()
    shutil.copytree(source,package,ignore=shutil.ignore_patterns('data'))
    check(package)
    identity='david-desktop-12h-'+stamp
    admin=read(workspace/'telemetry/dashboard-credential.json')
    base='https://167.99.233.125'
    enrollment=post(base+'/api/v1/enrollment',admin['token'],dict(worker_id=identity))
    credential=post(base+'/api/v1/enroll',enrollment['enrollment_code'],{})
    if credential.get('role')!='worker':raise SystemExit('Worker enrollment did not succeed')
    data=package/'data';data.mkdir()
    fd=os.open(data/'worker-credential.json',os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'w',encoding='utf-8') as out:json.dump(credential,out)
    started=datetime.now(timezone.utc);deadline=started+timedelta(hours=12)
    exe=package/'Civ Worker.exe'
    with (root/'controller.log').open('w') as log:
        child=subprocess.Popen([str(exe),'--profile','mixed','--workers','4','--hours','12'],
            cwd=package,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
    session=dict(output=str(root),package=str(package),pid=child.pid,worker_id=identity,
        started=started.isoformat(),expected_stop=deadline.isoformat(),
        expected_stop_local=deadline.astimezone().isoformat(),hours=12,workers=4,
        profiles=['army-aggressive','builder','balanced','science'],turn_limit=None,
        bot_sha256=manifest['sha256']['Civ Auto Player.exe'],package_version=manifest['version'],
        note='Independent new maps; operational soak test, not a matched road-policy comparison.')
    for path in (root/'session.json',latest):path.write_text(json.dumps(session,indent=2),encoding='utf-8')
    print(json.dumps(session,indent=2))


if __name__=='__main__':main()
