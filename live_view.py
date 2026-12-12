"""Read bounded, public game-window snapshots. No game control or capture here."""
import json,os,time
from pathlib import Path

def folder():return Path(os.environ.get('CIV_LIVE_DIRECTORY','/run/civ-live'))

def status(now=None):
    now=time.time() if now is None else now
    result=dict(available=False,refresh_seconds=3,message='Waiting for the server game window.')
    try:
        path=folder()/'status.json'
        if path.stat().st_size>8192:return result
        value=json.loads(path.read_text())
        if value.get('available') is False:
            checked=value.get('checked_at')
            if (type(checked) in (int,float) and -5<=now-checked<=20
                    and value.get('progress',{}).get('phase') == 'paused: low disk space'):
                result['message']='The simulation is paused because the server is low on disk space.'
            return result
        stamp=value.get('captured_at')
        if value.get('available') is not True or type(stamp) not in (float,int) or not -5<=now-stamp<=20:return result
        frame=folder()/'latest.png'
        if not 8<=frame.stat().st_size<=2*1024*1024 or abs(frame.stat().st_mtime-stamp)>5:return result
        result.update(available=True,captured_at=stamp,profile='Science first' if value.get('profile') == 'science' else 'Balanced',message='Server game',
            progress={k:v for k,v in value.get('progress',{}).items() if k in ('phase','turns','year') and type(v) in (str,int,float) and len(str(v))<80})
    except (OSError,ValueError,TypeError,AttributeError,OverflowError):pass
    return result

def frame():
    if not status()['available']:return None
    try:
        with (folder()/'latest.png').open('rb') as stream:data=stream.read(2*1024*1024+1)
        return data if data.startswith(b'\x89PNG\r\n\x1a\n') and len(data)<=2*1024*1024 else None
    except OSError:return None
