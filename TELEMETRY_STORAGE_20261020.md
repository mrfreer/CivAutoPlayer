# Smaller telemetry — October 20, 2026

The collector now compresses event records losslessly and accepts compressed
upload batches. No observation fields, decisions, outcomes or comparison
evidence were discarded. Original local episode files remain unchanged.

## Measured results

The existing database contained 395 runs and 614,881 events when migrated.
Its size fell from 611,414,016 bytes (583.1 MiB) to 305,176,576 bytes
(291.0 MiB): a 50.1% reduction. Counts, a deterministic digest of every logical
record, SQLite integrity and dashboard output all matched before the swap.
The live database can subsequently grow as the server worker uploads new games.

A representative game sent in batches of 128 events used 2,443,636 uncompressed
JSON bytes versus 190,244 gzip bytes: 92.2% less bandwidth in this sample. This
is not a universal compression guarantee and does not imply the same reduction
in SQLite file size.

After removal of the redundant raw database, free server space rose from about
472 MiB to 717 MiB, including the retained compressed original backup. The
512 MiB ingestion reserve remains unchanged. This improves capacity but does
not provide unlimited storage; longer-term retention or archival still matters.

## Compatibility and safety

The events table accepts both legacy JSON TEXT and versioned CIVZ1 compressed
BLOB records. Use telemetry_server.event_json or the event_json SQLite function
registered by telemetry_server.connect to decode payloads. Direct json_extract
on a compressed payload is not supported. API dashboard responses retain their
existing format, including verified paired-start evidence and final summaries.

The server accepts ordinary JSON clients and gzip ingestion requests. The two
MiB request limit applies to both wire size and decoded size. Unsupported
encodings and malformed gzip are rejected. Compressed retries preserve event
sequence checks and idempotency. A 507 response now stops the uploader sweep;
all remaining episodes stay queued. Logs include the HTTP status without
printing credentials or event contents.

Existing frozen workers continue to send plain JSON and benefit immediately
from server storage compression. The newly published private Windows package
20261020T160258Z adds compressed uploads and full-server backoff. Its bot is the
already prepared early-expansion build. The running server game's bot was not
replaced or restarted. Its uploader source is updated for future sessions;
the current Python runner retains its already imported uploader until restart.

## Backups and records

The pre-migration database is retained as a verified gzip archive on the server:
/var/lib/civcollector/collector-before-compression-20261020.sqlite.gz.
The user approved an additional copy under telemetry/backups on this computer;
both archive and decompressed database SHA-256 checks matched.

Daily backups now stream a consistent logical snapshot directly into gzip,
without a second full temporary database. The job keeps two verified daily
logical archives and preserves the free-space reserve. The original migration
archive is separate from that rotation. To restore a logical archive into a new
database, call telemetry_storage.restore_archive(archive_path, new_database_path).
This verifies its checksum, every table's record count, SQLite integrity and a
logical digest of the restored database. Never replace the live database while
the collector is running. Backups contain private game data and hashed worker
credentials and remain access restricted.

The first live streamed backup completed successfully at 12:11 p.m. EDT on
October 20: 620,021 events in a 31,971,966-byte archive (30.5 MiB). Final server
free space was about 684 MiB, with both collector and game worker still active.

The remaining October 19–20 desktop batch backlog stays LOCAL ONLY at the user's
explicit request. No manual backlog upload was started. Previously uploaded
records remain on the server. Do not resume that batch's uploader without new
authorization.

## Validation and release

Seventeen telemetry tests passed for transport compression, mixed legacy and
compressed records, retries, conflict rejection, comparison evidence, dashboard
compatibility, gzip limits, compaction and full-server backoff. An additional
streamed-backup test passed, including full restore and damaged-archive rejection.
The final Windows package passed its native --check, manifest hash verification,
ZIP integrity and credential-exclusion checks. Live health/dashboard checks
passed; the private package download returned 200 with admin authorization and
401 anonymously.

Package SHA-256: 6aa9b68a9c8c3c71a0984ae57ade88bc0f40fd49d0f33c2dfc4d88fd7ab2dd97.
Release measurements: build/telemetry-compression-release.json.
Local backup verification: build/telemetry-backup-verification-20261020.json.
