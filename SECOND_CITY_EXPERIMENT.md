# Safe second-city timing experiment

Prepared 2026-10-19. Experiment: paired-74463f4bf955.

A and B both use Balanced Bot from the same frozen executable. B alone revisits production promptly when it still has exactly one city, size at least two, no existing Settler, a free site, spare support, no disorder or nearby hostiles, and at least the required garrison (minimum two defenders). It waits at least ten turns between reviews. Defense production and existing Settlers are never interrupted, and invested improvements/wonders retain existing protection. The normal production chooser still applies all mandatory defense and modern-unit checks. No forced Settler override is added.

This is a production-review scheduling intervention. The baseline already prioritizes the second city when choosing production, so merely reordering its build list would not be a meaningful new policy.

Two historical one-city saved positions are frozen, with nearest rival cities approximately eleven and four geometric tiles away. These are quiet/close geography proxies, not verified enemy personality or navigable-route measurements. Each position has three A/B repeats: twelve sequential games in total, one DOSBox at a time. Seeds match inside each pair, order alternates, game assets and OCR inputs are frozen, and the loaded initial-state fingerprint must match. Horizons are 300 additional turns after loading each save, not turn 300 from a newly generated world. Historical human choices in these saves limit generalization.

Checkpoints at 100, 200 and 300 record cities, population, technology, gold, units and disorder. Reports include the first observed second city, treatment production-review count, paired starting-state checks and outcome type. An extra review is not itself proof of a successful production change. Inspect decision/action verification and city growth before crediting the intervention. Technical failures pause the sequence for review; they are not game defeats. Each attempt has a one-hour wall-clock ceiling.

If the treatment never triggers or both sides make the same effective decisions, this trial is inconclusive about stronger expansion policies. It must not be reported as evidence that expansion helps or hurts. Three repeats on two maps are a pilot and cannot establish a general winner.

The completed prior A/A experiment and its executable remain unchanged. This trial uses its own frozen binary and controller directory. Existing normal bots and the server are not replaced. Stop Desktop Comparison.cmd targets this trial after launch. Uploads use the already enrolled desktop comparison worker. The remote dashboard now displays rule comparisons. Uploads initially hit HTTP 507 because free space was below the collector reserve; targeted cache cleanup restored them. The first A job loaded successfully and its initial state was verified.

Plan: comparisons/second-city-20261019/plan.json
Selection evidence: comparisons/second-city-20261019/selection.json
Progress/report: comparisons/second-city-20261019/comparison-report.json
Runner log: comparisons/second-city-20261019/runner.log
Launch receipt exists only after a successful process start: comparisons/second-city-20261019/launch.json

Launch succeeded on October 19, 2026. Live publication verification observed the first run at turn 51 with records uploaded. The experiment remains in progress; no strategy result is available yet.
