"""Opt-in observation only: raw campaign slots and input-associated snapshots."""
import os
import terrain


def enabled():
    return os.environ.get('CIV_CAMPAIGN_TRACE') == '1'


def evidence(snapshot, me, ids):
    units=snapshot.units()
    own={u['id']:u for u in units if u['civ']==me}
    raw=snapshot.field('units')
    slots=[]
    for uid in sorted(ids):
        offset=(me*128+uid)*12
        record=raw[offset:offset+12]
        slots.append(dict(unit_id=uid,raw_hex=record.hex(),decoded=own.get(uid)))
    positions=[(u['x'],u['y']) for u in own.values() if u['id'] in ids]
    enemies=[u for u in units if u['civ']!=me and any(
        terrain.dist((u['x'],u['y']),p)<=3 for p in positions)]
    homes={u['home'] for u in own.values() if u['id'] in ids}
    cities=[c for c in snapshot.cities(me) if c['id'] in homes]
    return dict(native_turn=snapshot.native_turn,civ=me,slots=slots,
        nearby_foreign_units=enemies,home_cities=cities,
        home_supported_units=[u for u in own.values() if u.get('home') in homes],
        selector_hex=(snapshot.selection_signature() or b'').hex(),
        limits='Decoded absence is not a combat verdict. Raw bytes preserve slot evidence; nearby foreign units are not necessarily hostile.')


def record(bot, stage, snapshot=None, **details):
    if not enabled() or not getattr(bot,'recorder',None):return
    party=getattr(bot,'campaign',None)
    if party is None:return
    ids=getattr(bot,'campaign_trace_ids',set())|set(party.members)
    if not ids:return
    bot.campaign_trace_ids=ids
    try:
        s=snapshot if snapshot is not None else bot.snap(max_age=0)
        me=bot.my_civ(s) if s is not None else None
        if me is None:return
        data=evidence(s,me,ids)
        # Only unchanged refresh snapshots are suppressed. Every input is kept.
        if stage=='refresh' and data==getattr(bot,'campaign_trace_last',None):return
        bot.campaign_trace_last=data
        path=None
        index=getattr(bot,'campaign_trace_frames',0)
        if stage in ('before_input','after_input') and index<240:
            bot.campaign_trace_frames=index+1
            path=bot.recorder.directory/'diagnostics'/f'campaign-{index:03d}-{stage}.png'
            path.parent.mkdir(parents=True,exist_ok=True)
            bot.grab().img.save(path)
        bot.recorder.event('campaign_state_trace',turn=len(bot.turns_seen),stage=stage,
            phase=party.phase,tracked_ids=sorted(ids),evidence=data,
            screenshot=str(path) if path else None,**details)
    except (OSError,ValueError,AttributeError,TypeError) as exc:
        bot.recorder.event('campaign_trace_unavailable',stage=stage,error=repr(exc))
