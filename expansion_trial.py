"""Opt-in, single-rule trial: revisit safe second-city production promptly."""

VARIANTS = ('control', 'safe_second_city', 'early_city_roads', 'research_budget_recovery', 'early_first_scout', 'monarchy_affordability', 'monarchy_delay_15', 'nearby_tribal_villages', 'aggressive_tribal_villages', 'learned_defense_priority', 'donor_safety', 'founding_priority', 'fast_controller', 'quick_selection', 'viewport_selection', 'unit_readiness', 'actual_founders', 'sustained_army')


def review_due(*, variant, cities, units, city, nearby, defenders, need,
               cap, free_sites, production_name, protected, turn, last_review):
    """Never interrupt defense, invested buildings, disorder or support limits."""
    return (variant == 'safe_second_city' and len(cities) == 1
            and city['size'] >= 2 and not city['disorder'] and not nearby
            and not any(u['type'] == 'Settlers' for u in units)
            and len(defenders) >= max(2, need) and free_sites > 0
            and sum(u.get('home') == city['id'] for u in units) < cap
            and production_name not in ('Settlers', 'Militia', 'Phalanx',
                'Musketeers', 'Riflemen', 'Mech. Inf.')
            and not protected and turn - last_review >= 10)
