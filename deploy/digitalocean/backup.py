"""Consistent compressed logical snapshots; retain two verified daily copies."""
from datetime import datetime,timezone
from pathlib import Path
import telemetry_storage

def main():
    source=Path('/var/lib/civcollector/collector.sqlite')
    folder=Path('/var/backups/civcollector')
    folder.mkdir(mode=0o700,parents=True,exist_ok=True)
    stamp=datetime.now(timezone.utc).strftime('%Y%m%d')
    target=folder/('collector-'+stamp+'.jsonl.gz')
    temp=folder/('collector-'+stamp+'.jsonl.gz.tmp')
    report=telemetry_storage.archive_database(source,temp)
    temp.replace(target)
    for old in sorted(folder.glob('collector-*.jsonl.gz'),reverse=True)[2:]:old.unlink()
    print('Compressed database backup verified:',target.name,
          'events:',report['counts']['events'],'bytes:',target.stat().st_size,flush=True)


if __name__=='__main__':main()
