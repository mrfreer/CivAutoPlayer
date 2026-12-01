"""Evaluation harness, perception-accuracy oracle, and Victory/Defeat scoring.

Per CHARTER.md, ``civ_eval`` is the ONLY package permitted to perform read-only
DOSBox RAM inspection (``gamestate``, ``terrain``). Its outputs are used solely
for ground-truth scoring, debugging, and automated outcome detection — never as
inputs to the pure-vision gameplay agent.
"""
from civ_eval.oracle import (
    GameOutcome,
    OracleState,
    PerceptionScore,
    detect_outcome,
    extract_oracle_state,
    score_perception,
)

__all__ = [
    "GameOutcome",
    "OracleState",
    "PerceptionScore",
    "detect_outcome",
    "extract_oracle_state",
    "score_perception",
]
