"""Diagnose city bottlenecks from observed reserves, not invented income.

Food and shields in game memory are stockpiles. Their changes are evidence
about accumulation, not gross yields or proven unit upkeep. This observer
recommends inspections; it does not switch builds, disband units, or move workers.
"""
from copy import deepcopy

VERSION = 'city_productivity_v1'


class Monitor:
    """Keep three consecutive, comparable native-turn intervals per city.

    Repeated reads within a turn do not count as progress. Gaps, changed city
    identity/economy, and shield resets start a new observation window.
    """

    def __init__(self):
        self.turn = None
        self.previous = {}
        self.windows = {}
        self.reports = {}

    def observe(self, turn, cities, units, government):
        if type(turn) is not int:
            return {}
        if turn == self.turn:
            return deepcopy(self.reports)
        contiguous = self.turn is not None and turn == self.turn + 1
        previous = self.previous if contiguous else {}
        windows = self.windows if contiguous else {}
        current, next_windows, reports = {}, {}, {}
        for city in cities:
            cid = city['id']
            roster = tuple(sorted((u['id'], u['type']) for u in units
                                  if u.get('home') == cid))
            signature = tuple(city.get(k) for k in (
                'owner', 'name', 'x', 'y', 'size', 'production', 'buildings', 'disorder'
            )) + (government, roster)
            sample = (signature, city.get('food'), city.get('shields'))
            old = previous.get(cid)
            window = []
            if (old and old[0] == signature
                    and all(type(v) is int for v in (*old[1:], *sample[1:]))
                    and sample[2] >= old[2]):
                window = (windows.get(cid, []) + [
                    (sample[1] - old[1], sample[2] - old[2])
                ])[-3:]
            current[cid], next_windows[cid] = sample, window
            findings, actions = [], []
            if city.get('disorder'):
                findings.append('civil_disorder')
                actions.append('restore_order_before_optional_development')
            if len(window) == 3 and not city.get('disorder'):
                if all(food < 0 for food, _ in window):
                    findings.append('food_reserves_falling')
                    actions.append('inspect_worked_food_tiles_and_settler_food_cost')
                elif all(food == 0 for food, _ in window):
                    findings.append('food_reserves_stalled')
                    actions.append('inspect_food_balance_and_growth_limit')
                if all(shields == 0 for _, shields in window):
                    findings.append('shield_reserves_stalled')
                    actions.append('inspect_worked_shield_tiles_and_unit_support')
                elif all(shields <= 1 for _, shields in window):
                    findings.append('slow_shield_accumulation')
                    actions.append('compare_build_duration_with_city_output')
            reports[cid] = dict(
                version=VERSION, city_id=cid, city=city['name'], native_turn=turn,
                status='needs_review' if findings else (
                    'no_bottleneck_observed' if len(window) == 3 else 'insufficient_history'),
                findings=findings, recommended_actions=actions,
                evidence=dict(food_stock=sample[1], shield_stock=sample[2],
                              comparable_intervals=len(window),
                              food_changes=[d[0] for d in window],
                              shield_changes=[d[1] for d in window],
                              supported_units=len(roster)),
                limitations=['stock_changes_are_not_gross_yields',
                             'support_cost_unmeasured',
                             'between_observation_events_may_be_hidden'],
            )
        self.turn, self.previous = turn, current
        self.windows, self.reports = next_windows, reports
        return deepcopy(reports)
