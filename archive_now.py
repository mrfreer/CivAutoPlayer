"""Fixed local action for the website button; never interpret a supplied URI."""
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess

BASE=Path(__file__).resolve().parent


def request_sync():
    folder=BASE/'telemetry/server-archive'
    folder.mkdir(parents=True,exist_ok=True)
    requested=datetime.now(timezone.utc).isoformat()
    (folder/'sync-request.json').write_text(json.dumps(dict(requested_at=requested,source='website_button')))
    # The launcher reuses the running downloader, or starts it if necessary.
    result=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive',
        '-ExecutionPolicy','Bypass','-File',str(BASE/'Start Server Archive.ps1')],
        cwd=BASE,capture_output=True,text=True,timeout=30,
        creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    (folder/'browser-trigger.json').write_text(json.dumps(dict(requested_at=requested,
        launcher_returncode=result.returncode),indent=2))
    result.check_returncode()


if __name__=='__main__':request_sync()
