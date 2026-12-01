"""Long-term strategy: a scoreboard and a game plan.

Every turn the scoreboard compares us with the rival civilizations (from
game memory). Every PLAN_EVERY turns - or right away after a big event
(city lost, war declared) - the model writes a game plan:

  phase          expand | consolidate | defend | wonders | tech
  city_target    how many cities we are aiming for
  research_goal  the technology everything works toward (prerequisites
                 are researched on the way)
  roles          each city's job: settlers | builder | fortress | wonder
  stance         peace | guarded | war
  why            one or two sentences

Every city and research decision then gets the plan as context, so the
decisions add up to a strategy. If the model is unavailable or answers
nonsense, plan_by_rules() writes a sound expert plan instead.
"""
import json
import time

import strategy

PLAN_EVERY = 10
PHASES = ("expand", "consolidate", "defend", "wonders", "tech")
ROLES = ("settlers", "builder", "fortress", "wonder")
STANCES = ("peace", "guarded", "war")


def scoreboard(s, me, free_sites):
    """Our numbers and the rivals' (best and average), plain dict."""
    def civ_stats(c):
        cities = s.cities(c)
        units = s.units(c)
        return {
            "cities": len(cities),
            "population": sum(x["size"] for x in cities),
            "techs": sum(1 for t in range(80) if _knows(s, c, t)),
            "military": sum(1 for u in units if u["attack"] > 0 and u["type"] != "Settlers"),
            "settlers": sum(1 for u in units if u["type"] == "Settlers"),
            "gold": s.gold(c),
            "government": s.government(c),
        }
    ours = civ_stats(me)
    rivals = [civ_stats(c) for c in range(1, 8) if c != me and s.cities(c)]
    best = {k: max((r[k] for r in rivals), default=0)
            for k in ("cities", "population", "techs", "military")}
    avg = {k: round(sum(r[k] for r in rivals) / len(rivals), 1) if rivals else 0
           for k in ("cities", "population", "techs", "military")}
    return {"year": s.year, "us": ours, "rivals_best": best, "rivals_avg": avg,
            "rival_count": len(rivals), "free_city_sites": free_sites,
            "at_war_with": [s.civ_name(c) for c in range(1, 8)
                            if c != me and s.diplomacy(me, c).get("war")]}


def _knows(s, civ, tech):
    try:
        return s.knows(civ, tech)
    except Exception:
        return False


def plan_by_rules(board, city_names, capital, profile='standard', techs_known=()):
    """A sensible default plan from Civ1 expert practice."""
    us = board["us"]
    threatened = bool(board["at_war_with"])
    if threatened and us["military"] < 2 * max(1, us["cities"]):
        phase = "defend"
    elif board["free_city_sites"] > 0 and us["cities"] < 12:
        phase = "expand"
    elif us["government"] in ("Despotism", "Anarchy") or us["population"] < 3 * us["cities"]:
        phase = "consolidate"
    elif us["techs"] < board["rivals_avg"]["techs"]:
        phase = "tech"
    else:
        phase = "wonders"
    goal = ("Monarchy" if us["government"] in ("Despotism", "Anarchy") else
            "Currency" if us["techs"] < 12 else
            "Philosophy" if us["techs"] < 18 else "Gunpowder")
    roles = {}
    for i, name in enumerate(city_names):
        if name == capital:
            roles[name] = "wonder" if phase == "wonders" else ("settlers" if phase == "expand" else "builder")
        elif phase == "expand":
            roles[name] = "settlers" if i % 3 != 2 else "builder"
        elif phase == "defend":
            roles[name] = "fortress"
        else:
            roles[name] = "builder"
    target = min(12, us["cities"] + board["free_city_sites"])
    if profile=='science':
        import strategy
        goal=next((t for t in strategy.SCIENCE_TECH_PLAN if t not in techs_known),'Fusion Power')
        phase='defend' if phase=='defend' else 'expand' if us['cities']<3 and board['free_city_sites'] else 'tech'
        roles={name:('fortress' if phase=='defend' else 'settlers' if phase=='expand' else 'builder') for name in city_names}
        return dict(phase=phase,city_target=max(us['cities'],min(target,8)),research_goal=goal,roles=roles,
                    stance='guarded' if threatened else 'peace',why='science: research infrastructure and spaceship technologies; shared survival safeguards')
    return {"phase": phase, "city_target": max(target, us["cities"]),
            "research_goal": goal, "roles": roles,
            "stance": "guarded" if threatened else "peace",
            "why": "rules: expand while there is free land, Monarchy early, "
                   "then economy and science; defend when at war"}


class Strategist:
    def __init__(self, brain=None, log=print):
        self.brain = brain
        self.log = log
        self.plan = None
        self.plan_turn = -999
        self.last_board = None
        self.history = []          # (turn, board) for the record

    def due(self, turn, board):
        if self.plan is None or turn - self.plan_turn >= PLAN_EVERY:
            return True
        prev = self.last_board
        if prev is None:
            return False
        lost_city = board["us"]["cities"] < prev["us"]["cities"]
        new_war = set(board["at_war_with"]) - set(prev["at_war_with"])
        return lost_city or bool(new_war)

    def update(self, turn, board, city_names, capital, techs_known):
        """Refresh the plan if due. Returns the plan."""
        if not self.due(turn, board):
            self.last_board = board
            return self.plan
        fallback = plan_by_rules(board, city_names, capital,getattr(self,'profile','standard'),techs_known)
        plan = fallback
        source = "rules"
        if self.brain and getattr(self,'profile','standard')!='science':
            plan, source = self._ask_model(board, city_names, capital, techs_known, fallback)
        self.plan, self.plan_turn, self.last_board = plan, turn, board
        self.history.append((turn, board, plan))
        self.log(f"  GAME PLAN ({source}): phase {plan['phase']}, aim for "
                 f"{plan['city_target']} cities, research toward {plan['research_goal']}, "
                 f"stance {plan['stance']} - {plan['why']}")
        self.log("    roles: " + ", ".join(f"{c}={r}" for c, r in plan["roles"].items()))
        return plan

    def _ask_model(self, board, city_names, capital, techs_known, fallback):
        state = ("SCOREBOARD (us vs rivals):\n" + json.dumps(board, indent=1) +
                 f"\nOur cities: {', '.join(city_names)} (capital {capital})"
                 f"\nTechnologies we know: {', '.join(techs_known) or 'none'}"
                 f"\nPrevious plan: {json.dumps(self.plan) if self.plan else 'none'}")
        question = ("Write our GAME PLAN for the next 10 turns. Reply with JSON: "
                    '{"phase": one of ' + json.dumps(list(PHASES)) +
                    ', "city_target": number, "research_goal": a technology name, '
                    '"roles": {city: one of ' + json.dumps(list(ROLES)) + '}, '
                    '"stance": one of ' + json.dumps(list(STANCES)) +
                    ', "why": "one or two sentences"}')
        raw = self.brain.ask_json(question, state)
        plan = dict(fallback)
        if not isinstance(raw, dict):
            return fallback, "rules (model failed)"
        if raw.get("phase") in PHASES:
            plan["phase"] = raw["phase"]
        try:
            plan["city_target"] = max(len(city_names), min(20, int(raw.get("city_target"))))
        except (TypeError, ValueError):
            pass
        if plan["phase"] == "expand":
            plan["city_target"] = max(plan["city_target"],
                                      len(city_names) + min(board["free_city_sites"], 6))
        goal = str(raw.get("research_goal", ""))
        known_names = {t.lower(): t for t in strategy.TECH_PLAN}
        if goal.lower() in known_names and goal not in techs_known:
            plan["research_goal"] = known_names[goal.lower()]
        roles = raw.get("roles") if isinstance(raw.get("roles"), dict) else {}
        plan["roles"] = {c: (roles.get(c) if roles.get(c) in ROLES else fallback["roles"].get(c, "builder"))
                         for c in city_names}
        if raw.get("stance") in STANCES:
            plan["stance"] = raw["stance"]
        plan["why"] = str(raw.get("why", ""))[:300] or fallback["why"]
        return plan, "model"

    def text(self):
        """The plan as a few lines for decision prompts."""
        if not self.plan:
            return "No game plan yet."
        p = self.plan
        return (f"CURRENT GAME PLAN: phase={p['phase']}; aim for {p['city_target']} cities; "
                f"research toward {p['research_goal']}; stance={p['stance']}. "
                f"City roles: " + ", ".join(f"{c}={r}" for c, r in p["roles"].items()) +
                f". Reason: {p['why']}")
