"""Prefer attainable optional investments using the game's displayed ETA.

This is a time-to-first-building heuristic, not an estimate of economic value.
Unknown OCR, invested shields and urgent production retain the original choice.
"""

OPTIONAL_RULES = {
    'builder_infrastructure', 'science_research', 'science_economy',
    'large_city_economy', 'development_fallback',
}
ECONOMY = {'Library', 'MarketPlace', 'Courthouse', 'University', 'Bank', 'Granary'}


def reconsider(baseline, rule, candidates, context):
    report = dict(version='construction_budget_v1', baseline=baseline,
                  selected=baseline, reason='retain_original')
    if (context.get('construction_budget', True) is False
            or rule not in OPTIONAL_RULES or baseline not in ECONOMY
            or context.get('stored_shields') != 0
            or context.get('threatened') or context.get('disorder')
            or context.get('campaign_role') or context.get('army_production_role')):
        return baseline, report
    turns = context.get('build_turns', {})
    valid = lambda value: type(value) is int and value > 0
    original = turns.get(baseline)
    if not valid(original) or original <= 30:
        return baseline, report
    eligible = [item for item, source in candidates
                if source in OPTIONAL_RULES and item in ECONOMY
                and valid(turns.get(item)) and turns[item] <= 15
                and turns[item] * 2 <= original]
    if not eligible:
        return baseline, report
    selected = min(eligible, key=lambda item: turns[item])
    report.update(selected=selected, reason='finish_optional_building_sooner',
                  baseline_turns=original, selected_turns=turns[selected])
    return selected, report
