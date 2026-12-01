"""Strict game-tick labels for learned defense, without relabeling old files."""
from collections import Counter
import turn_accounting

VERSION='city_defense_native_labels_v1'
CALENDAR={turn_accounting.year_at(t):t for t in range(2001)}

def canonical_events(events):
    """Historical decoded years reconstruct ticks; gaps stay missing, never filled."""
    decisions={e.get('observation_id') for e in events if e['type']=='decision'}
    ticks={};counts=Counter();previous=None
    for event in events:
        if (event['type']!='observation' or not event.get('periodic',True) or not event.get('observation')
                or event.get('observation_id') in decisions):continue
        observation=event['observation'];year=observation.get('year');native=observation.get('native_turn')
        if native is None:
            native=CALENDAR.get(year) if type(year) is int else None;method='decoded_year_reconstruction'
        else:method='native_counter'
        if type(native) is not int or native<0 or turn_accounting.year_at(native)!=year:
            counts['invalid_clock']+=1;continue
        if previous is not None and native<previous:raise ValueError('regressing_game_clock')
        previous=native
        if native in ticks:counts['duplicate_tick']+=1;continue
        ticks[native]={**event,'turn':native+1};counts[method]+=1
    return list(ticks.values()),dict(counts)
