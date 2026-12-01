"""Pure-vision persistent World Belief Model (strictly fog-of-war safe).

Architectural invariant: no module in ``civ_world`` may ever import
``gamestate`` or ``terrain`` or access DOSBox memory.
"""
from civ_world.belief import CityBelief, WorldBelief

__all__ = ["CityBelief", "WorldBelief"]
