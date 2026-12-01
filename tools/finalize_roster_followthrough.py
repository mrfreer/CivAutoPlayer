"""Select the local package after roster/campaign validation; no upload."""
import json
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import paired_comparison as paired
from tools.run_quick_selection_comparison import audit


def main():
    live=paired.read(ROOT/'build/roster-followthrough-replay-latest.json')
    assert live['phase']=='finished' and live['passed'],live
    binary=ROOT/'dist-roster-followthrough/Civ Auto Player.exe'
    checked=audit(binary,'roster-followthrough-verified-tests.log',
                  ('gamestate','unit_roster','campaign','project_safety','unit_readiness','worker_notice'))
    scenes=paired.read(ROOT/'build/roster-followthrough-screen-audit.json')
    assert scenes['passed']
    receipt=paired.read(ROOT/'build/worker-package-latest.json');folder=Path(receipt['folder'])
    manifest=paired.read(folder/'package-manifest.json')
    assert all(paired.digest(folder/name)==digest for name,digest in manifest['sha256'].items())
    assert paired.digest(folder/'Civ Auto Player.exe')==paired.digest(binary)
    assert paired.digest(receipt['archive'])==receipt['sha256']
    assert (ROOT/'build/roster-worker-check.log').read_text().strip()=='Package verified: '+receipt['version']
    decision=paired.read(ROOT/'build/caesarea-production-replay-20261028.json')
    assert decision['baseline_replayed']=='MarketPlace' and decision['candidate_replayed']=='City Walls'
    release=paired.read(ROOT/'build/irrigation-recovery-candidate.json')
    release.update(receipt)
    release.update(policy='city_roster_followthrough_v1',bot_sha256=paired.digest(binary),
                   regression_tests=checked['tests'],server_deployed=False,
                   roster_followthrough=dict(policy='fresh_city_roster_v1',cached_max_age_turns=3,
                       cached_foreign_city_invalidated=True,assembly_stall_turns=8,
                       frozen=checked,live=live,scene_cases=len(scenes['cases']),
                       historical_production_replay=decision))
    for name in ('civbot.py','gamestate.py','unit_roster.py','campaign.py','production.py','project_safety.py'):
        release['source_sha256'][name]=paired.digest(ROOT/name)
    paired.write(ROOT/'build/roster-followthrough-candidate.json',release)
    paired.write(ROOT/'build'/('roster-followthrough-candidate-'+receipt['version']+'.json'),release)
    print(json.dumps(dict(version=release['version'],tests=checked['tests'],live_passed=True,
                          roster_refreshes=live['roster_refreshes'],scene_cases=len(scenes['cases']))))


if __name__=='__main__':main()
