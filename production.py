"""Read Civ's "What shall we build in X?" menu and pick something sensible."""
import re

import ocr
import menus
import strategy
import expansion_policy
import construction_budget

TITLE_INK = (235, 235, 235)

DEFENDERS = ["Mech. Inf.", "Riflemen", "Musketeers", "Phalanx", "Militia"]
# Chariots/Catapults are the strong early attackers; Cavalry and Legions
# are poor value in Civ1, so they come last.
ATTACKERS = ["Armor", "Artillery", "Cannon", "Knights", "Chariot", "Catapult",
             "Cavalry", "Legion"]
COUNTERATTACKERS = ["Armor", "Artillery", "Cannon", "Catapult", "Knights",
                   "Chariot", "Cavalry", "Legion"]
IMPROVEMENTS = ["Temple", "Library", "MarketPlace", "Harbour", "Granary",
                "Courthouse", "Aqueduct", "City Walls", "University", "Bank",
                "Cathedral", "Colosseum", "Sewer System", "Factory",
                "Power Plant", "Hydro Plant", "Stock Exchange", "Mass Transit",
                "Supermarket", "Research Lab", "Recycling Center"]
OTHER_UNITS = ["Settlers", "Diplomat", "Caravan", "Trireme", "Sail", "Frigate",
               "Ironclad", "Cruiser", "Transport", "Battleship", "Carrier",
               "Submarine", "Fighter", "Bomber", "Nuclear"]
# Recognised but never chosen deliberately (upkeep with little benefit).
AVOID = ["Barracks", "Palace", "Coastal Fortress", "SAM Battery", "SDI Defense"]
KNOWN = DEFENDERS + ATTACKERS + IMPROVEMENTS + OTHER_UNITS + AVOID
WONDERS = ["Apollo Program", "Colossus", "Copernicus' Observatory",
           "Cure For Cancer", "Darwin's Voyage", "Great Library", "Great Wall",
           "Hanging Gardens", "Hoover Dam", "Isaac Newton's College",
           "J.S. Bach's Cathedral", "King Richard's Crusade", "Lighthouse",
           "Magellan's Expedition", "Manhattan Project", "Marco Polo's Embassy",
           "Michelangelo's Chapel", "Oracle", "Pyramids",
           "Shakespeare's Theatre", "United Nations", "Women's Suffrage",
           "Adam Smith's Trading Co.", "SS Structural", "SS Component",
           "SS Module", "Mfg. Plant", "Nuclear Plant", "Solar Plant",
           "Super Highways", "Police Station", "Port Facility"]
VOCAB = set(KNOWN + WONDERS)

ITEM_RE = re.compile(r"\((\d+|\?+) turns?\b")


class MenuItems(list):
    """Recognised rows plus the font's actual keyboard-navigation pitch."""
    def __init__(self, values=(), pitch=8):
        super().__init__(values)
        self.pitch = pitch
        self.turns = {}


def navigation_steps(items, current, target):
    """Count physical rows, including any row OCR failed to recognise."""
    pitch = getattr(items, "pitch", 8)
    delta = items[target][1] - items[current][1]
    return delta // pitch if delta % pitch == 0 else None


def read_menu(frame):
    """Return (city_name, [(name, y, x)]) or None if no production menu."""
    px = frame.px
    items, title_y = MenuItems(pitch=8), None
    y = 8
    while y <= 200 - ocr.LINE_H:
        chars = ocr.read_chars(px, 0, 320, y, learn=False)
        text = "".join(c for c, _ in chars)
        m = ITEM_RE.search(text)
        if m:
            raw_end = m.start()
            while raw_end > 0 and text[raw_end - 1] == " ":
                raw_end -= 1
            raw = text[:raw_end]
            hit = ocr.resolve(raw, VOCAB)
            if hit:
                name, k = hit
                ocr.learn_from(chars[k:raw_end], name)
            else:
                name = raw.split("  ")[-1].strip(" ?") or raw
            # Click just left of the "(" - inside the item's row.
            segs = ocr.segment(px, 0, 320, y)
            x = max(segs[m.start()][0] - 10, 0) if m.start() < len(segs) else 160
            items.append((name, y, x))
            if m.group(1).isdigit():
                items.turns[name] = int(m.group(1))
            if title_y is None:
                title_y = y - 8
            y += 8
        elif items and y - items[-1][1] <= 12 and re.search(r"\bmore\b", text.lower()) and "turn" not in text.lower():
            segs = ocr.segment(px, 0, 320, y)
            x = segs[-1][0] if segs else items[-1][2]
            items.append(("More...", y, x))
            y += 8
        else:
            y += 1
    if not items:
        return read_small_menu(frame)
    # A sprite or unreadable turn count can hide the first item. The title
    # then sits more than one row above the first recognised item.
    m = None
    for candidate_y in range(title_y, 7, -1):
        title = ocr.read_line(px, 0, 320, candidate_y, ink=TITLE_INK, learn=False)
        m = re.search(r"build in ([A-Za-z?][A-Za-z? .'-]*?)\?", title)
        if m:
            break
    if m:
        # Unit sprites can obscure a row's turn-count delimiter. Recover only
        # uniquely identified unit prefixes inside this verified dialog, with
        # a complete ADM suffix and the same physical eight-pixel row pitch.
        title_pos = menus.find_text(frame, 'What shall we build in ' + m.group(1) + '?', ink=TITLE_INK)
        bounds = menus.dialog_bounds(frame, title_pos[1], title_pos[0]) if title_pos else None
        if bounds:
            left, top, right, bottom = bounds
            present = {y for _, y, _ in items}
            for yy in range(title_pos[0] + 8, bottom - ocr.LINE_H + 1, 8):
                if yy in present:
                    continue
                text = ocr.read_line(px, left, right, yy, learn=False).strip()
                damaged = re.fullmatch(r"([A-Za-z][A-Za-z .'-]{3,})[? ()0-9]*turns?, ADM:[0-9]+/[0-9]+/[0-9]+\)", text)
                if not damaged:
                    continue
                prefix = damaged.group(1).strip()
                if sum(ch.isalpha() for ch in prefix) < 4:
                    continue
                hits = [name for name in DEFENDERS + ATTACKERS + OTHER_UNITS if name.startswith(prefix)]
                if len(hits) == 1:
                    items.append((hits[0], yy, left + 12))
            items.sort(key=lambda row: row[1])
    return (m.group(1) if m else None), items


def resolve_city(title, known):
    """Recover missing OCR letters only against one exact-length known city."""
    if not title or '?' not in title:
        return title
    if sum(c.isalpha() for c in title) < 3:
        return None
    pattern = ''.join('.' if c == '?' else re.escape(c) for c in title)
    matches = [name for name in known if re.fullmatch(pattern, name, re.IGNORECASE)]
    return matches[0] if len(matches) == 1 else None


SMALL_RE = re.compile(r"\(([0-9O?]+) TURNS?\b")
_UPPER = {w.upper(): w for w in VOCAB}


def read_small_menu(frame):
    """Long build lists (20+ items) are drawn in a small capitals font,
    5 pixels high on a 6-pixel pitch. Returns (CITY NAME in capitals,
    [(name, y, x)]) or None."""
    px = frame.px
    items, title_y = MenuItems(pitch=6), None
    y = 8
    while y <= 200 - 6:
        chars = ocr.read_chars(px, 0, 320, y, h=5, learn=False, font="small")
        text = "".join(ch for ch, _ in chars)
        m = SMALL_RE.search(text)
        if not m:
            if items and y - items[-1][1] <= 10 and re.search(r"\bmore\b", text.lower()) and "turn" not in text.lower():
                segs = ocr.segment(px, 0, 320, y, 5)
                x = segs[-1][0] if segs else items[-1][2]
                items.append(("More...", y, x))
                y += 6
            else:
                y += 1
            continue
        raw = text[:m.start()].rstrip()
        hit = ocr.resolve(raw, _UPPER)
        name = _UPPER[hit[0]] if hit else raw.split("  ")[-1].strip(" ?").title()
        segs = ocr.segment(px, 0, 320, y, 5)
        x = max(segs[m.start()][0] - 10, 0) if m.start() < len(segs) else 160
        items.append((name, y, x))
        duration = m.group(1).replace('O', '0')
        if duration.isdigit():
            items.turns[name] = int(duration)
        if title_y is None:
            title_y = y - 6
        y += 6
    if not items:
        return None
    title = ocr.read_line(px, 0, 320, title_y, h=5, ink=TITLE_INK, learn=False,
                          font="small")
    m = re.search(r"BUILD IN (.+?)\?", title)
    return (m.group(1) if m else None), items


def best_defender(names):
    return next((d for d in DEFENDERS if d in names), None)


def highlighted_item(frame, items, bounds=None):
    """Index of the cyan production row; never guess when it is absent."""
    if not items:
        return None
    ys = [y for _, y, _ in items]
    pitch = getattr(items, "pitch", 8)
    x0 = max(min(x for _, _, x in items) - 30, 0)
    left,top,right,bottom=bounds if bounds is not None else (x0,0,min(320,x0+200),200)
    scores = []
    for y in ys:
        score = 0
        for yy in range(max(top, y - 1), min(bottom, y + pitch - 1)):
            for x in range(left, right):
                r, g, b = frame.px[x, yy]
                score += r < 120 and g > 200 and b > 200
        scores.append(score)
    index = max(range(len(items)), key=scores.__getitem__)
    return index if scores[index] >= 40 else None


class Planner:
    """Per-city build orders tuned for the hardest levels.

    Every city: a defender, Settlers, then a Temple early (riots are the
    main killer at Emperor), a second defender, and more Settlers while
    there is room to expand. The capital also works through the key
    happiness/science wonders.
    """

    def __init__(self):
        self.decisions = {}   # city -> number of choices made
        self.chosen = {}      # city -> list of names
        self.capital = None

    def choose(self, city, names, n_cities):
        """Pick one of `names` for `city`."""
        key = city or "?"
        if self.capital is None and city:
            self.capital = city
        n = self.decisions.get(key, 0)
        self.decisions[key] = n + 1
        history = self.chosen.setdefault(key, [])

        def best(pref):
            for p in pref:
                if p in names:
                    return p
            return None

        defenders_built = sum(h in DEFENDERS for h in history)
        defender = best(DEFENDERS) if defenders_built < (4 if key == self.capital else 3) else None
        improvement = best(IMPROVEMENTS)
        wonder = best(strategy.WONDER_PLAN) if key == self.capital else None
        settlers = "Settlers" if n_cities < 14 else None
        capital = key == self.capital
        walls = "City Walls" if capital and "City Walls" not in history else None
        if n == 0:
            plan = [best(DEFENDERS)]                       # garrison
        elif n == 1:
            plan = [settlers, "Temple"]    # a 2nd city early: losing the only
                                           # city ends the game
        elif n == 2:
            plan = [best(DEFENDERS) if capital else settlers, settlers]
        elif n == 3:
            plan = [walls, settlers, "Temple"]             # capital: walls
        else:
            slot = (n - 4) % 4
            plan = {
                0: [walls, settlers, "Temple", improvement],
                1: ["Temple", wonder, improvement],
                2: [settlers, improvement],
                3: [defender, wonder, improvement],
            }[slot]
        plan += [improvement, wonder, settlers, best(DEFENDERS)]
        for p in plan:
            if p and p in names:
                history.append(p)
                return p
        # Nothing on the plan: a wonder or other item, never an AVOID one.
        pick = next((x for x in names if x not in KNOWN),
                    next((x for x in names if x not in AVOID), names[0]))
        history.append(pick)
        return pick


class BuildPlan(list):
    """Keep existing priority order while identifying its decision rules."""
    def __init__(self):
        super().__init__();self.reasons=[]

    def add(self, reason, *items):
        self.extend(items);self.reasons.extend([reason]*len(items))


def choose_by_rules(names, c, trace=None):
    """Pick from `names` using the city's real state (from game memory).

    c: dict with defenders, n_cities, settlers (alive, ours), size,
    capital, disorder, coastal, threatened.
    Expansion first (more cities = more of everything), but never an
    empty city, and riots fixed before anything else.
    """
    def best(pref):
        return next((p for p in pref if p in names), None)

    original_names=list(names)
    if c.get('reserve_capital_growth') and any(n != 'Settlers' and n not in WONDERS for n in names):
        names = [n for n in names if n != 'Settlers']

    # Do not lock a young empire into a wonder while waiting for population
    # or support room for its next founder. Apply this before support filtering
    # so a wonder cannot become the only remaining non-unit fallback.
    if c.get('expansion_priority_v2', True) and c['n_cities'] < expansion_policy.EARLY_CITIES:
        ordinary = [n for n in names if n not in WONDERS]
        if ordinary:
            names = ordinary
    # Keep expansion and fallback choices inside the same support budget.
    full = c.get("supported", 0) >= c.get("cap", c["size"] + 1)
    if full:
        non_units = [n for n in names if n not in DEFENDERS + ATTACKERS + OTHER_UNITS]
        if non_units and c["defenders"] >= 1:
            names = non_units
        elif "Settlers" in names and len(names) > 1:
            names = [n for n in names if n != "Settlers"]
    elif c["size"] < 2 and "Settlers" in names and len(names) > 1:
        names = [n for n in names if n != "Settlers"]
    defender = best(DEFENDERS)
    plan = BuildPlan()
    if c["defenders"] < 1:
        plan.add('missing_home_guard',defender)
    # A small city can only pay for about size+1 units; the game disbands
    # anything beyond that, so don't build military units it can't keep.
    full = c.get("supported", 0) >= c.get("cap", c["size"] + 1)
    if full:
        defender = None
    if c["disorder"]:
        plan.add('riot_relief','Temple')
    # Support saturation must not turn an active siege into a MarketPlace
    # choice. Walls do not add unit support; happiness still comes first.
    if c['threatened']:
        if c['defenders'] < c.get('garrison_target',3):plan.add('threatened_garrison',defender)
        plan.add('threatened_city_walls','City Walls')
    if c["threatened"] and c["defenders"] < 3:
        plan.add('threatened_minimum_guard',defender)
    # Out of date garrison (e.g. Militia when Musketeers are available):
    # every city gets at least one up-to-date defender before anything else,
    # bigger cities two.
    if c.get("modern", 1) < 1:
        plan.add('modernize_home_guard',defender)
    # The first four cities are a shared obligation across personalities.
    # A missing founder precedes optional scouts and opening/campaign armies.
    if c.get('expansion_priority_v2', True) and expansion_policy.wants_founder(c):
        plan.add('early_four_city_founder','Settlers')
    # Establish one cheap land scout after a current home guard, before
    # optional second guards, expansion and personality infrastructure.
    if (c.get('first_scout_priority') and not full and not c['disorder']
            and not c['threatened'] and c['defenders']>=c.get('scout_garrison_target',2)
            and not c.get('explorer_production_committed') and not c.get('spare_military')):
        plan.add('first_scout',best(['Militia','Cavalry','Chariot']) or defender)
    # A committed aggressive campaign gets its missing units after immediate
    # defense and happiness, before optional expansion and extra garrisons.
    if (c.get('sustained_army') and not full and not c['disorder'] and not c['threatened']
            and c.get('dedicated_defenders',0)>=c.get('garrison_target',2)):
        if c.get('army_production_role')=='attacker':plan.add('sustained_army_attacker',best(COUNTERATTACKERS))
        elif c.get('army_production_role')=='escort':plan.add('sustained_army_escort',defender)
    if (c.get('bot_profile') in ('army-aggressive','surprise-attack') and not full and not c['disorder']
            and c.get('dedicated_defenders',0)>=c.get('campaign_garrison_target',c.get('garrison_target',2))):
        if c.get('campaign_role')=='attacker':plan.add('aggressive_campaign_attacker',best(COUNTERATTACKERS))
        elif c.get('campaign_role')=='escort':plan.add('aggressive_campaign_escort',defender)
    # Prepare a mobile attacker from the opening, even before a target is
    # discovered. Keep a current home defender and room for a future founder.
    if (c.get('bot_profile') in ('army-aggressive','surprise-attack') and not full and not c['disorder']
            and not c['threatened'] and c.get('dedicated_defenders',0)>=1
            and c.get('counterattackers',0)<1
            and c.get('cap',c['size']+1)-c.get('supported',0)>=2):
        plan.add('opening_mobile_attacker',best(COUNTERATTACKERS))
    if not c.get('expansion_priority_v2', True) and expansion_policy.wants_founder(c):
        plan.add('previous_order_early_founder','Settlers')
    if c["capital"] and c["defenders"] < 2 and (c["size"] >= 3 or c["n_cities"] >= 3):
        plan.add('capital_second_guard',defender)
    if c.get("modern", 2) < 2 and (c["capital"] or c["size"] >= 5):
        plan.add('large_city_modern_guards',defender)
    role = c.get("role", "builder")
    # An audited frontier is a recurring obligation, ahead of optional
    # personality infrastructure. Existing immediate defense/founder rules win.
    if (c.get('exploration_audited') and not full and not c['disorder'] and not c['threatened']
            and c['defenders']>=c.get('garrison_target',2)):
        if (c.get('need_explorer') and not c.get('spare_military')
                and not c.get('explorer_production_committed')):
            plan.add('recurring_land_scout',best(['Militia','Cavalry','Chariot']) or defender)
        if c.get('need_ship') and c['coastal']:plan.add('sea_exploration',c.get('exploration_ship'))
    target = c.get("city_target", 12)
    actual_founders = c.get('founder_counting',False) and c['n_cities']>=expansion_policy.EARLY_CITIES
    settlement_units = c.get('founders',c['settlers']) if actual_founders else c['settlers']
    committed = settlement_units + c.get('settlers_building', 0)
    room = c.get("free_sites", 1) > committed
    want_settlers = c["n_cities"] + committed < target and room
    if role == "fortress" and c["defenders"] < 3:
        plan.add('fortress_role',defender,'City Walls')
    # Established builders and scientists also fulfill an active campaign;
    # otherwise their infrastructure/research would always precede the army.
    if (c.get('bot_profile') in ('builder','science','balanced')
            and c.get('campaign_economy_ready') and not full and not c['disorder']
            and c.get('dedicated_defenders',0)>=c.get('campaign_garrison_target',c.get('garrison_target',2))):
        if c.get('campaign_role')=='attacker':plan.add('established_campaign_attacker',best(COUNTERATTACKERS))
        elif c.get('campaign_role')=='escort':plan.add('established_campaign_escort',defender)
    if c.get('bot_profile')=='science' and not c['disorder'] and not c['threatened']:
        # Shared defense and support checks above remain ahead of research.
        plan.add('science_spaceship','Apollo Program','SS Structural','SS Component','SS Module')
        if want_settlers and c['n_cities']<3 and c['size']>=2 and c['settlers']==0 and not full:
            plan.add('science_initial_expansion','Settlers')
        if c['size']>=3:
            plan.add('science_research','Library','University')
            if c['capital']:plan.add('science_capital_wonders',"Copernicus' Observatory","Isaac Newton's College")
            plan.add('science_economy','MarketPlace','Bank','Granary')
    if ((c.get('bot_profile') == 'builder' or c.get('builder_priority')) and not full and not c['disorder']
            and not c['threatened'] and c.get('dedicated_defenders', 0) >= c.get('garrison_target', 2)):
        if want_settlers and c['size'] >= 2 and settlement_units < 3:
            plan.add('builder_expansion','Settlers')
        if c['size'] >= 3:
            plan.add('builder_infrastructure','Granary','Library','MarketPlace')
    if (not full and not c['disorder']
            and c.get('dedicated_defenders', 0) >= c.get('campaign_garrison_target',c.get('garrison_target',2))):
        # Defense emergencies above still take priority. Once the garrison is
        # sufficient, nearby enemies must not permanently veto assembling the
        # very army intended to attack them.
        if c.get('campaign_role') == 'attacker':
            plan.add('campaign_attacker',best(COUNTERATTACKERS))
        elif c.get('campaign_role') == 'escort':
            plan.add('campaign_escort',defender)
    # One mobile reserve per city, after dedicated defenders and happiness.
    # Do not mistake the reserve itself for the garrison it must leave behind.
    if (not full and not c['disorder']
            and c.get('dedicated_defenders', 0) >= c.get('garrison_target', 2)
            and c.get('counterattackers', 0) < 1
            and (c['threatened'] or (c['n_cities'] >= 2 and c['size'] >= 3))):
        plan.add('mobile_reserve',best(COUNTERATTACKERS))
    if want_settlers and c["size"] >= 2 and (role == "settlers" or c["n_cities"] == 1):
        plan.add('settlement_role','Settlers')  # before optional scouts
    # Build scouts only after the city has its full garrison, and only
    # when no spare military unit is already available to take the role.
    garrison_target = c.get("garrison_target", 2 if c["capital"] or c["size"] >= 3 else 1)
    if (c.get("need_explorer") and not full and not c["threatened"]
            and c["defenders"] >= garrison_target
            and not c.get("spare_military", False)):
        plan.add('additional_scout',best(['Chariot','Knights','Cavalry','Militia']) or defender)
    if c["size"] >= 4:
        plan.add('growth_happiness','Temple')
    if role == "wonder" and c["defenders"] >= 2:
        plan.add('wonder_role',best(strategy.WONDER_PLAN))
    if want_settlers and settlement_units < 3 and role != 'fortress':
        plan.add('further_expansion','Settlers')
    if not c["capital"] and c["defenders"] < 2 and c["size"] >= 3:
        plan.add('secondary_city_guard',defender)
    if c["size"] >= 5:
        plan.add('large_city_economy','Library','MarketPlace')
    if c["coastal"] and c["size"] >= 4:
        plan.add('coastal_growth','Harbour')
    if c["capital"] and c["n_cities"] >= 5 and c["defenders"] >= 2:
        plan.add('established_capital_wonder',best(strategy.WONDER_PLAN))
    if c["size"] >= 7:
        plan.add('large_city_growth','Aqueduct','Granary')
    plan.add('development_fallback',"Library", "MarketPlace", "Courthouse", "University", "Bank",
             "Cathedral", "Colosseum", "Sewer System", "Factory",
             best(strategy.WONDER_PLAN), "Settlers")
    if c["defenders"] < 2 or c.get("modern", 2) < 2:
        plan.add('fallback_guard',defender)
    pick=next((p for p in plan if p and p in names),None)
    rule=next((reason for p,reason in zip(plan,plan.reasons) if p and p in names),'available_item_fallback')
    if pick is None:pick=next((x for x in names if x not in AVOID), names[0])
    pick, budget = construction_budget.reconsider(
        pick, rule, [(p, reason) for p, reason in zip(plan, plan.reasons) if p in names], c)
    if pick != budget['baseline']:
        rule = 'construction_budget'
    if trace is not None:
        trace['construction_budget'] = budget
        blockers=[]
        if 'Settlers' in original_names and c.get('reserve_capital_growth') and 'Settlers' not in names:
            blockers.append('capital_reserved_for_growth')
        if 'Settlers' not in original_names:blockers.append('not_in_menu')
        if c['size']<2:blockers.append('city_size_below_two')
        if full:blockers.append('unit_support_full')
        if c['disorder']:blockers.append('city_disorder')
        if c['threatened']:blockers.append('nearby_hostiles')
        if c['defenders']<1:blockers.append('missing_home_guard')
        if c.get('modern',1)<1:blockers.append('obsolete_home_guard')
        if not room:blockers.append('available_sites_committed')
        if c['n_cities']+committed>=target:blockers.append('city_target_committed')
        if settlement_units>=3:blockers.append('three_settlement_units_already_active')
        if role=='fortress':blockers.append('fortress_role_limits_later_expansion')
        if pick!='Settlers' and 'Settlers' in plan and 'Settlers' in names:
            blockers.append('higher_priority_rule_won')
        trace.update(version='production_reasons_v1',selected=pick,winning_rule=rule,
            settler_constraints=blockers,filtered_options=[p for p in original_names if p not in names],
            support=dict(used=c.get('supported',0),cap=c.get('cap',c['size']+1)),
            expansion=dict(cities=c['n_cities'],target=target,workers_and_founders=c['settlers'],
                actual_founders=c.get('founders'),counting_actual_founders=bool(actual_founders),
                settlement_units=settlement_units,queued=c.get('settlers_building',0),committed=committed,
                free_sites=c.get('free_sites',1)),
            candidates=[dict(item=p,rule=reason,available=bool(p and p in names))
                        for p,reason in zip(plan,plan.reasons)])
    return pick


def reflect_on_build(baseline, city, explanation, *, treasury):
    """Compare discretionary investments using verified menu candidates."""
    discretionary = {
        'builder_expansion', 'builder_infrastructure', 'further_expansion',
        'science_research', 'science_economy', 'large_city_economy',
        'coastal_growth', 'large_city_growth', 'development_fallback',
    }
    report = dict(version='production_reflection_v1', baseline=baseline, selected=baseline)
    if (city['threatened'] or city['disorder'] or city.get('campaign_role')
            or city.get('army_production_role') or explanation['winning_rule'] not in discretionary):
        report['reason'] = 'priority_rule_retained'
        return baseline, report

    science = city.get('bot_profile') == 'science'
    low_treasury = treasury < 10 * city['n_cities']
    scores = {
        'Settlers': (7, 'claim_uncommitted_city_site'),
        'Granary': (6 if city['size'] <= 4 else 4, 'support_population_growth'),
        'Harbour': (6, 'support_coastal_growth'),
        'Aqueduct': (8, 'support_large_city_growth'),
        'Library': (8 if science else 5, 'increase_research'),
        'University': (8 if science else 5, 'increase_research'),
        'MarketPlace': (9 if low_treasury else 5, 'increase_tax_income'),
        'Bank': (9 if low_treasury else 5, 'increase_tax_income'),
    }
    candidates = {}
    for option in explanation['candidates']:
        item, rule = option['item'], option['rule']
        if not option['available'] or rule not in discretionary or item not in scores:
            continue
        # The generic fallback can list Settlers even with no open sites.
        if item == 'Settlers' and rule not in {'builder_expansion', 'further_expansion'}:
            continue
        score, benefit = scores[item]
        candidates.setdefault(item, dict(item=item, score=score, benefit=benefit, rule=rule))
    report.update(candidates=list(candidates.values()), treasury=treasury,
                  low_treasury=low_treasury)
    if baseline not in candidates or len(candidates) < 2:
        report['reason'] = 'insufficient_comparable_options'
        return baseline, report
    pick = max(candidates, key=lambda item: (candidates[item]['score'], item == baseline))
    report.update(selected=pick, reason='compare_strategic_benefits')
    return pick, report
