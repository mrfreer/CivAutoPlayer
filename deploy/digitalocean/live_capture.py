"""Publish one game-window PNG from the worker's private X display; no archive."""
import argparse,json,os,re,struct,subprocess,time,zlib
from pathlib import Path

def run(args):
    return subprocess.run(args,check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=8).stdout

def xwd_png(raw):
    if len(raw)<100:raise ValueError('Short XWD')
    h=struct.unpack('>25I',raw[:100])
    size,version,fmt,depth,width,height,offset,order,unit,bitorder,pad,bpp,stride,visual,red,green,blue,bits,entries,ncolors,*_=h
    if version!=7 or fmt!=2 or offset or bpp not in (16,24,32) or not (1<=width<=1920 and 1<=height<=1200):raise ValueError('Unsupported XWD layout')
    start=size+ncolors*12
    if size<100 or stride<width*(bpp//8) or len(raw)<start+stride*height:raise ValueError('Invalid XWD length')
    def channel(value,mask):
        if not mask:return 0
        shift=(mask&-mask).bit_length()-1
        maximum=mask>>shift
        return ((value&mask)>>shift)*255//maximum
    pixels=memoryview(raw)[start:];rows=bytearray();step=bpp//8
    for y in range(height):
        rows.append(0);row=pixels[y*stride:(y+1)*stride]
        if order==0 and (red,green,blue)==(0xff0000,0xff00,0xff):
            for x in range(0,width*step,step):rows.extend((row[x+2],row[x+1],row[x]))
        else:
            for x in range(0,width*step,step):
                value=int.from_bytes(row[x:x+step],'little' if order==0 else 'big')
                rows.extend((channel(value,red),channel(value,green),channel(value,blue)))
    def chunk(kind,data):return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data)&0xffffffff)
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>2I5B',width,height,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(rows,3))+chunk(b'IEND',b'')

def capture():
    pid=int(run(['systemctl','show','civ-wine-worker','-p','MainPID','--value']))
    if pid<=1:raise RuntimeError('Worker offline')
    group=Path(f'/proc/{pid}/cgroup').read_text();display=auth=None
    for proc in Path('/proc').glob('[0-9]*'):
        try:
            args=(proc/'cmdline').read_bytes().decode().split('\0')
            if Path(args[0]).name=='Xvfb' and (proc/'cgroup').read_text()==group:
                display=args[1];auth=args[args.index('-auth')+1];break
        except (OSError,ValueError,IndexError,UnicodeError):continue
    if not display or not auth:raise RuntimeError('Display unavailable')
    prefix=['nsenter',f'--mount=/proc/{pid}/ns/mnt','--','env',f'DISPLAY={display}',f'XAUTHORITY={auth}']
    tree=run(prefix+['/usr/bin/xwininfo','-root','-tree']).decode(errors='replace')
    matches=re.findall(r'^\s*(0x[0-9a-fA-F]+)\s+"([^"\n]*)".*?(\d+)x(\d+)\+',tree,re.M)
    windows=[(wid,int(w)*int(h)) for wid,title,w,h in matches if 'dosbox' in title.lower() and int(w)>=300 and int(h)>=180]
    if not windows:raise RuntimeError('Game window unavailable')
    wid=max(windows,key=lambda pair:pair[1])[0]
    return xwd_png(run(prefix+['/usr/bin/xwd','-id',wid,'-silent']))

def public_progress():
    try:
        report=json.loads(Path('/var/lib/civwine/report.json').read_text())
        progress=report.get('progress',{})
        return {key:progress[key] for key in ('phase','turns','year') if key in progress and isinstance(progress[key],(str,int,float))}
    except (OSError,ValueError,TypeError):return {}

def atomic(path,data):
    temporary=path.with_suffix('.tmp');temporary.write_bytes(data);temporary.chmod(0o644);temporary.replace(path)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--once',action='store_true');ap.add_argument('--output',type=Path,default=Path('/run/civ-live'));args=ap.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    while True:
        started=time.monotonic()
        try:
            frame=capture();atomic(args.output/'latest.png',frame)
            status=dict(available=True,captured_at=time.time(),refresh_seconds=3,profile='science',progress=public_progress())
        except Exception:
            status=dict(available=False,checked_at=time.time(),refresh_seconds=3,message='Waiting for the server game window.',progress=public_progress())
        atomic(args.output/'status.json',json.dumps(status).encode())
        if args.once:
            print(json.dumps(status));return
        time.sleep(max(.1,3-(time.monotonic()-started)))

if __name__=='__main__':main()
