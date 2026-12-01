# Civ Auto-Player testing standard

Use this protocol for changes that can affect a whole game. Run the relevant focused tests and the full regression suite before testing a new executable. Build it from the tested source in a clean build directory and verify the executable before launch.

## Fresh-start comparison

The active profile is **Standard**, with aggressive military hut exploration.
Compare revisions or individual policies of this one bot. Personality tournaments
are retired. Before broad comparisons, reproduce each reliability failure in a
focused scenario and verify the resulting game state, not just the issued input.
Keep offline regression success separate from live-game confirmation.

1. **Freeze four different pre-founding starts before looking at outcomes.** Use turn zero when available. The DOS Game menu can omit Save at turn zero. In that case, pass one turn without moving the Settlers or founding, verify their positions and zero cities, and record the native turn 1 exception. Save the game and map together. Both arms of a pair load exact copies of those files. Use Prince and Standard for the current project baseline unless the test specifically concerns difficulty or profile.
2. **Name and record both arms.** A is the last known baseline. B is the candidate. Record binary and start checksums, policy flags, profile, difficulty, bot seeds, and horizon. Keep settings and the game assets matched within each pair. For an isolated strategy test, use the same current build with only the policy under test changed.
3. **Pilot one matched pair for 10 native turns.** Both games must load the intended start, confirm a capital, and reach the exact turn limit with usable logs. Inspect any failure before starting the full comparison. Restart from the original save for the full comparison.
4. **Run four pairs to 150 native turns or confirmed defeat.** That is eight games, with at most two active workers. Estimate wall-clock limits from the pilot and record them before launch. Use a progress watchdog and a batch stop control. Preserve the results of failed attempts and identify any separately authorized reruns.

## Report the outcomes

For each arm and map, report:

- Turn of the first verified capital.
- Cities held and total population at elapsed turns 50, 100, and 150, where observed.
- First observed acquisition of Monarchy and Gunpowder, and the first adoption of Monarchy if recorded. Identify milestones already present at the start.
- Exact horizon, confirmed defeat, or technical stop, with elapsed native turns and the reason. Mark missed checkpoints and unobserved milestones explicitly. Separate a defeat from a technical stop or a technology that was still unresearched at the horizon.

Compare within each pair and show the individual results. Four maps are a first comparison, and the combined candidate only measures the combined effect. Test a proposed growth-and-science opening separately with only that policy changed. Look for faster research and higher population while tracking cities held and defeats.

## Targeted saved-position checks

Run short scenario tests alongside the fresh-start comparison for behavior that may never occur in the opening:

| Scenario | Evidence to look for |
|---|---|
| Gaza with an unsuitable approach | The target screen records the reason and declines to reserve an army for the bad target. Track independent counterattacks separately. |
| Viable attack on arrival | A screened staging tile, a connected road, and a sufficiently fast attacker. Verify arrival, movement remaining, the attack order in the same native turn, and where the reserve stayed. Record combat and ownership outcomes separately from orders. |
| Discretionary production in a secure, developed city | At least two eligible builds enter reflection. Record the baseline choice, alternatives, reasons, selected build, and whether the game accepted it. |

Record whether each scenario reached the decision it was meant to exercise. A run that ends without reaching that decision leaves a coverage gap.

