"""Recognize the thin Civilization Note error header, not underlying map art."""
VERSION='worker_notice_recovery_v1'
LIGHT=(247,85,85)
DARK=(130,32,20)
# Native 320x200 coordinates. Verified title ink shared across 45 overnight
# failure frames; variable map pixels beneath the lower title are excluded.
INK=(0x1ee64824cee67b85d2ee,0x249582d244921049241,0x6496835244911049241,
     0x2494825244f09048c41,0x1e464824ce497bbdccee)
CLEAR=(0x119b7db3119847a2d11,0x1db6a7d2dbb6defb6dbe,0,0,0)


def signature(frame):
    px=getattr(frame,'px',None)
    if px is None:return None
    if px[56,16]!=LIGHT or px[263,16]!=LIGHT:return None
    if not all(px[x,16]==LIGHT for x in range(56,264)):return None
    # A missing ERROR.TXT collapses the body into a five-pixel bar. With the
    # resource restored the same title has a tall body; do not require the
    # malformed bar's bottom edge at y=20.
    if not all(px[x,y]==DARK for y in (17,18) for x in (60,100,200,260)):return None
    for row,(ink,clear) in enumerate(zip(INK,CLEAR)):
        bits=sum(int(px[121+x,19+row]==(0,0,0))<<x for x in range(77))
        if bits&ink!=ink or bits&clear:return None
    return 'civilization_note'


def hidden_rejection(snapshot,me,info,context,now):
    """Only a recent verified worker command can authorize hidden-note cancel."""
    if not context or context.get('job') not in ('irrigate','mine','road') or now-context['issued']>15 or context['native_turn']!=snapshot.native_turn:return False
    if context['civ']!=me or info.type!='Settlers' or snapshot.civ_id(info.civ)!=me:return False
    d=snapshot.selection_diagnostics(me)
    if not d['layout_verified'] or (d.get('owner'),d.get('displayed'),d.get('cursor'))!=(-3988,5114,context['unit_id']):return False
    return any(u['id']==context['unit_id'] and u['type']=='Settlers' and (u['x'],u['y'])==tuple(context['location'])
        for u in snapshot.units(me))
