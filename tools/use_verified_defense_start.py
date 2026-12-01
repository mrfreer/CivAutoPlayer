"""Publish the fully verified threatened-city start; exclude the ambiguous control."""
from pathlib import Path
import json,sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import gamestate,paired_comparison as paired
roots=sorted((ROOT/'build').glob('defense-priority-verified-*'))
target=next(root/'start-01' for root in reversed(roots) if (root/'start-01/snapshot.bin').exists())
snap=gamestate.Snapshot((target/'snapshot.bin').read_bytes())
original=gamestate.Snapshot((ROOT/'build/defense-start-survey-20261027T190323Z/CIVIL7/snapshot.bin').read_bytes())
assert snap.native_turn==original.native_turn==200 and snap.cities()==original.cities()
fields=('treasury','advances','unit_counts','city_counts','diplomacy')
assert all(snap.field(k)==original.field(k) for k in fields)
differences=[(i,a,b) for i,(a,b) in enumerate(zip(original.field('cities'),snap.field('cities'))) if a!=b]
assert differences==[(202,4,0)]
unit=next(u for u in snap.units(1) if u['id']==28);assert unit['type']=='Phalanx' and not unit['fortified'] and not unit['sentry']
saved=target/'CIVIL0.SVE';assert saved.stat().st_size==37856 and paired.digest(saved)==paired.digest(target/'game/CIVIL0.SVE')
source=Path('C:/Users/David/Downloads/CIVILIZATION/CIVIL7.SVE')
receipt=dict(output=str(target.parent),starts=[dict(saved=str(saved),saved_sha256=paired.digest(saved),source=str(source),source_sha256=paired.digest(source),
    donor_city='Coventry',unit_id=28,native_turn=200,year=1,decoded_cities_unchanged=True,ui_city_flag_changes=differences,
    unchanged_fields=list(fields),native_turn_unchanged=True,live_ram_written=False,
    verification='completed ordinary UI save independently reloaded and checked; only donor city flag 0x04 cleared')],
    diagnostic_saved_position_trial=True,fresh_game_performance_claim=False,
    excluded_control='The quiet save had an additional undocumented city-record change; excluded rather than relaxing validation.')
(ROOT/'build/defense-priority-starts-latest.json').write_text(json.dumps(receipt,indent=2));print(json.dumps(receipt,indent=2))
