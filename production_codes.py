"""DOS Civ non-unit production codes, using the shipped game's table.

Source: CIV.EXE SHA256
31e35b01f4d00df81685dfcb81e6de196a3876bd2afff6e39cbbfd964f5852ad.
Its ordered names run from Palace (file offset 150777) to Cure for Cancer
(151848), following NONE. Code = 256 - table index, Palace at index 1.
The five distinct codes in the November 25 run independently match this order.
Names use the bot's menu vocabulary. This decodes the selected project, not
whether it has completed. Unknown/modded codes must not be guessed.
"""

NON_UNITS = (
    'Palace', 'Barracks', 'Granary', 'Temple', 'MarketPlace', 'Library',
    'Courthouse', 'City Walls', 'Aqueduct', 'Bank', 'Cathedral', 'University',
    'Mass Transit', 'Colosseum', 'Factory', 'Mfg. Plant', 'SDI Defense',
    'Recycling Center', 'Power Plant', 'Hydro Plant', 'Nuclear Plant',
    'SS Structural', 'SS Component', 'SS Module', 'Pyramids', 'Hanging Gardens',
    'Colossus', 'Lighthouse', 'Great Library', 'Oracle', 'Great Wall',
    "Magellan's Expedition", "Michelangelo's Chapel", "Copernicus' Observatory",
    "Shakespeare's Theatre", "Isaac Newton's College", "J.S. Bach's Cathedral",
    "Darwin's Voyage", 'Hoover Dam', "Women's Suffrage", 'Manhattan Project',
    'United Nations', 'Apollo Program', 'SETI Program', 'Cure for Cancer',
)
BY_CODE = {255 - index: name for index, name in enumerate(NON_UNITS)}
ALIASES = {'Recycling Cntr.': 'Recycling Center',
           'J.S.Bach\'s Cathedral': "J.S. Bach's Cathedral"}


def decode(code):
    return BY_CODE.get(code) if type(code) is int else None


def canonical(name):
    return ALIASES.get(name, name)
