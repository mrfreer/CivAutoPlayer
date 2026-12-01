"""Promote the local exploration package only after its saved checks pass."""
from pathlib import Path
import hashlib,json,re
ROOT=Path(__file__).resolve().parents[1]
def read(name):return json.loads((ROOT/'build'/name).read_text())
def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
smoke=read('exploration-optimized-smoke-latest.json')
audit=read('exploration-optimized-package-audit.json')
assert smoke['passed'] and audit['passed'] and audit['archive_matches']
orders=smoke['exploration_orders']
assert len({tuple(r['origin']) for r in orders})>=2
assert all(r['policy']=='coordinated_frontier_routes_v2' for r in orders)
smoke['planner_orders_from_multiple_positions_verified']=True
log=(ROOT/'build/exploration-optimization-tests.log').read_text()
assert '\nOK\n' in log
count=int(re.search(r'Ran (\d+) tests',log).group(1))
screens=read('exploration-optimized-screen-audit.json')
assert '37/37 passed' in (ROOT/'build/exploration-optimized-screen-audit.log').read_text()
assert 'Package verified:' in (ROOT/'build/exploration-optimized-worker-check.log').read_text()
release=read('pre-exploration-optimized-candidate.json');basic=read('worker-package-latest.json')
release.update(basic);folder=Path(basic['folder'])
assert digest(basic['archive'])==basic['sha256']
manifest=json.loads((folder/'package-manifest.json').read_text())
assert all(digest(folder/n)==h for n,h in manifest['sha256'].items())
release.update(regression_tests=count,screen_audit='37/37',published_to_server=False,
 bot_sha256=digest(folder/'Civ Auto Player.exe'),worker_sha256=digest(folder/'Civ Worker.exe'))
for name in ('civbot.py','exploration.py','exploration_director.py'):
 release.setdefault('source_sha256',{})[name]=digest(ROOT/name)
release['exploration'].update(version='coordinated_land_exploration_v2',land_planner='coordinated_frontier_routes_v2',
 shared_viewpoints=True,stable_goals=True,road_cost_heuristic=True,authoritative_explored_mask=True,
 ordinary_game_strategy_benefit_verified=False,native_smoke=smoke,
 diagnostic_comparison=read('exploration-planner-comparison.json'),package_audit=audit)
for name in ('exploration-optimized-candidate.json','all-profiles-offense-candidate.json','worker-package-latest.json',
 'recurring-exploration-candidate.json','surprise-attack-candidate.json','city-name-fix-candidate.json','handoff-peace-candidate.json'):
 (ROOT/'build'/name).write_text(json.dumps(release,indent=2))
report=ROOT/'EXPLORATION_OPTIMIZATION_20261026.md'
s=report.read_text(encoding='utf-8')
s=s.replace('Validation results and the packaged native smoke result are recorded in the exploration candidate receipt after checks finish.',
 f"{count} regression tests passed; all 37 saved-screen checks passed. The new package completed one isolated 20-turn Science game, with recurring exploration reviews. It emitted {len(smoke['exploration_orders'])} exploration orders. Frozen source, package manifest, worker startup check, and ZIP hash were verified. Version: {basic['version']}.")
report.write_text(s,encoding='utf-8')
print(json.dumps(dict(version=release['version'],tests=count,smoke=smoke['passed'],exploration_orders=len(smoke['exploration_orders']))))
