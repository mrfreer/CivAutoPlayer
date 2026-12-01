"""Readiness only permits full identification; it never authorizes an order."""
VERSION='bounded_unit_readiness_v1'
POLL_SECONDS=.15
PASS_SECONDS=1.2
STALL_SECONDS=30.0


def classify(info,snapshot,me):
    if not info.valid:return 'panel_transition'
    if snapshot is None or me is None or not hasattr(snapshot,'selected_unit_id'):
        return 'memory_unavailable'
    if snapshot.selected_unit_id(me) is None:return 'selector_transition'
    if hasattr(snapshot,'civ_id') and snapshot.civ_id(info.civ)!=me:
        return 'panel_transition'
    # A readable own exhausted unit still goes through existing identification
    # and bounded selection-advance handling. Do not wait forever for moves.
    return 'ready'
