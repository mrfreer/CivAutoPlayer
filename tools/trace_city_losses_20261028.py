"""Read-only trace of the four-worker October 28 stability batch."""
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import bot_profiles


def distance(a, b):
    dx = abs(a[0] - b[0])
    return max(min(dx, 80 - dx), abs(a[1] - b[1]))


def main():
    source = json.loads((ROOT / 'build/two-hour-irrigation-results.json').read_text())
    batch = Path(source['session']['output'])
    losses, runs = [], []
    for episode in sorted(batch.glob('worker-*/trials/attempt-*/episodes/*')):
        events = [json.loads(line) for line in (episode / 'events.jsonl').open(encoding='utf-8')]
        observations = [e['observation'] for e in events if e['type'] == 'observation' and e.get('observation')]
        clocks = {}
        for o in observations:
            clocks[o['native_turn']] = o
        snapshots = sorted(clocks.values(), key=lambda o: o['native_turn'])
        decisions = [e for e in events if e['type'] == 'decision' and e.get('kind') == 'production']
        campaign = [e for e in events if e['type'].startswith('campaign_')]
        siege, actions = {}, []
        for o in snapshots:
            for u in o['units']:
                if u['type'] not in ('Catapult', 'Cannon', 'Artillery'):
                    continue
                k = (u['id'], u['type'])
                rec = siege.setdefault(k, dict(unit_id=u['id'], unit_type=u['type'], first_native=o['native_turn'],
                                              last_native=o['native_turn'], positions=set()))
                rec['last_native'] = o['native_turn']
                rec['positions'].add((u['x'], u['y']))
        # Pair only the next act input before another resolved identity/clock.
        # This is observed input association, not a reconstructed policy reason.
        for i, e in enumerate(events):
            if e['type'] != 'unit_identity_resolved' or e.get('unit_type') not in ('Catapult', 'Cannon', 'Artillery'):
                continue
            for nxt in events[i+1:]:
                if nxt['type'] in ('unit_identity_resolved', 'game_clock'):
                    break
                if nxt['type'] == 'input_sent' and nxt.get('purpose') == 'act':
                    actions.append(dict(unit_id=e['unit_id'], turn=e['turn'], identity_sequence=e['sequence'],
                                        input_sequence=nxt['sequence'], key=nxt['key'], position=[e['x'], e['y']]))
                    break
        for before, after in zip(snapshots, snapshots[1:]):
            world = {(c['id'], c['x'], c['y']): c for c in after.get('city_danger', {}).get('world_cities', [])}
            for city in before['cities']:
                key = city['id'], city['x'], city['y']
                if key not in world or world[key]['owner'] == before['civ']:
                    continue
                tick = after['native_turn']
                history = []
                for o in snapshots:
                    if not tick - 10 <= o['native_turn'] < tick:
                        continue
                    c = next((c for c in o['cities'] if (c['id'], c['x'], c['y']) == key), None)
                    if c is None:
                        continue
                    guards = [u for u in o['units'] if (u['x'], u['y']) == key[1:]]
                    enemies = [u for u in o.get('city_danger', {}).get('hostile_units', [])
                               if distance((u['x'], u['y']), key[1:]) <= 3]
                    history.append(dict(native_turn=o['native_turn'], city=c, gold=o['gold'],
                                        decoded_units_at_city=guards, recorded_hostiles_within_three=enemies))
                losses.append(dict(run_id=episode.name, city=city['name'], city_key=key,
                                   previous_native=before['native_turn'], lost_native=tick,
                                   new_owner=world[key]['owner'], history=history,
                                   recent_production=[e for e in decisions if e.get('city') == city['name']
                                                      and tick - 20 <= e.get('turn', -999) - 1 < tick]))
        for rec in siege.values():
            rec['positions'] = sorted(rec['positions'])
        runs.append(dict(run_id=episode.name, episode=str(episode),
                         observed_native_boundaries=len(snapshots),
                         economy_ready_boundaries=sum(bot_profiles.campaign_ready(o['cities'], o['gold']) for o in snapshots),
                         siege=list(siege.values()), siege_act_keys=dict(Counter(a['key'] for a in actions)),
                         siege_actions=actions, campaign_events=campaign))
    report = dict(batch=str(batch), losses=losses, runs=runs,
                  limits='Ownership transitions are confirmed. Unit rosters include hidden-unit cache reconstruction; '
                         'they do not prove living garrison strength or the combat sequence. '
                         'Idle campaign candidate rejection reasons and siege wait reasons were not logged. '
                         'Economy gate counts use the unchanged source helper and recorded snapshots; '
                         'they do not prove refresh_campaign was invoked at each boundary. '
                         'Production/campaign event turn is usually native+1; ownership history uses native counters.')
    output = ROOT / 'build/city-loss-attack-trace-20261028.json'
    output.write_text(json.dumps(report, indent=2), encoding='utf-8')
    print('Ownership losses:', len(losses))
    for r in runs:
        print(r['run_id'], 'ready', r['economy_ready_boundaries'], '/', r['observed_native_boundaries'],
              'siege', len(r['siege']), 'keys', r['siege_act_keys'],
              'plans', sum(e['type'] == 'campaign_planned' for e in r['campaign_events']))


if __name__ == '__main__':
    main()
