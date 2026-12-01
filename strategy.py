"""High-level strategy: research order, government, luxuries, wonders.

The reasoning is written up in "Civ Auto Player - Strategy Guide.txt".
"""

# Research order. The first one available in the science menu is chosen.
TECH_PLAN = [
    # 1. Basics and a real government.
    "Bronze Working",      # Phalanx (defence 2)
    "Alphabet",
    "Ceremonial Burial",   # Temples
    "Code of Laws",
    "Monarchy",            # out of Despotism: its -1 penalty cripples cities
    "Masonry",             # City Walls, Great Wall, Pyramids
    # 2. Straight to Gunpowder: Musketeers (defence 3) hold almost anything
    #    the AI has for centuries. Prerequisites are researched on the way.
    "Gunpowder",
    "Currency",            # MarketPlace
    "Mysticism",           # Temples x2
    "Writing",
    "Mathematics",
    "Astronomy",
    "Philosophy",          # free advance if first
    "The Republic",
    "Trade",               # caravans, Great Library, Marco Polo
    # 3. Straight to Conscription: Riflemen (defence 5).
    "Conscription",
    "University",
    "Banking",
    "Navigation",
    "Physics",
    "Theory of Gravity",   # Isaac Newton's College
    "Railroad",            # production boost
    "Industrialization",
    # 4. Labor Union: Mech. Inf. (defence 6); armour for counter-attacks.
    "Labor Union",
    "Automobile",          # Armor
    "The Corporation",
    "Democracy",
    "Refining",
    "Electronics",         # Hoover Dam
    "Steel",
    "Computers",
    "Flight",
    "Combustion",
    "Plastics",
    "Advanced Flight",
    "Rocketry",
    "Space Flight",
    "Superconductor",
    "Fusion Power",
    "Atomic Theory",
    "Nuclear Fission",
    "Nuclear Power",
    "Recycling",
    "Robotics",
    "Genetic Eng",
]

# Government to pick when the game asks (first available wins).
GOVERNMENT_PLAN = ["Monarchy", "Communism", "Despotism"]

# Wonders the capital works on, in order of value at high difficulty.
WONDER_PLAN = [
    # Rated best by experienced players; early wonders that expire (Great
    # Wall, Oracle, Lighthouse...) are skipped or left until last.
    "Pyramids",
    "Colossus",              # + Copernicus in the same city = science city
    "Copernicus' Observatory",
    "Michelangelo's Chapel", # Cathedral in every city
    "Great Library",
    "J.S. Bach's Cathedral",
    "Isaac Newton's College",
    "Magellan's Expedition",
    "Women's Suffrage",
    "Hoover Dam",
    "Shakespeare's Theatre",
    "King Richard's Crusade",
    "Marco Polo's Embassy",
    "Hanging Gardens",
    "Oracle",
]

# Tax: run science high from the start (little gold is needed early).
# Raised 10% whenever the game warns that funds are running low.
TAX_START = 10
SCIENCE_TECH_PLAN = ['Bronze Working','Alphabet','Ceremonial Burial','Code of Laws','Monarchy',
    'Writing','Literacy','The Republic','Currency','Trade','Mathematics','Astronomy',
    'University','Philosophy','Physics','Theory of Gravity','Railroad','Industrialization',
    'Electricity','Electronics','Computers','Rocketry','Space Flight','Plastics',
    'Superconductor','Fusion Power']
TAX_MAX = 60

# Luxury tax: raised 10% each time a city riots, lowered again after a
# quiet spell, never above this cap.
LUX_MAX = 60          # the most Despotism allows
LUX_QUIET_TURNS = 12


_REQ = None


def _prereqs():
    """{tech: [prerequisites]} from the Civilopedia data used by the quiz."""
    global _REQ
    if _REQ is None:
        try:
            import quiz
            _REQ = quiz.library()[0]
        except Exception:
            _REQ = {}
    return _REQ


def _ancestors(tech, req, seen=None):
    seen = set() if seen is None else seen
    for p in req.get(tech) or []:
        if p not in seen:
            seen.add(p)
            _ancestors(p, req, seen)
    return seen


def pick_tech(options, profile='standard',exploration_goal=None):
    """First goal in TECH_PLAN that is available - or, if it isn't yet,
    an available tech on the way to it."""
    req = _prereqs()
    plan = SCIENCE_TECH_PLAN if profile=='science' else TECH_PLAN
    if profile in ('army-aggressive','surprise-attack'):
        plan = ['Bronze Working','Mathematics','The Wheel'] + TECH_PLAN
    if exploration_goal=='sea':
        plan=['Map Making','Navigation']+plan
    for t in plan:
        if t in options:
            return t
        on_way = [o for o in options if o in _ancestors(t, req)]
        if on_way:
            return on_way[0]
    return options[0]


def pick_government(options):
    for g in GOVERNMENT_PLAN:
        if g in options:
            return g
    return None
