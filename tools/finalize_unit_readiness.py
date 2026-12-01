"""Publish only a manifest-verified local candidate after live wait coverage."""
from pathlib import Path
import json,hashlib
ROOT=Path(__file__).resolve().parents[1]


def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    replay=json.loads((ROOT/'build/unit-readiness-replay-latest.json').read_text())
    assert replay['phase']=='finished' and replay['passed'] and replay['live_wait_covered']
    assert replay['inputs_during_wait']==0 and replay['quick_reads']==0
    basic=json.loads((ROOT/'build/worker-package-latest.json').read_text())
    folder=Path(basic['folder']);manifest=json.loads((folder/'package-manifest.json').read_text())
    assert all(digest(folder/name)==sha for name,sha in manifest['sha256'].items())
    assert digest(folder/'Civ Auto Player.exe')==replay['bot_sha256']==digest(ROOT/'dist-unit-readiness/Civ Auto Player.exe')
    assert digest(basic['archive'])==basic['sha256']
    assert 'Package verified:' in (ROOT/'build/unit-readiness-worker-check.log').read_text()
    release=dict(basic,bot_sha256=replay['bot_sha256'],regression_tests=replay['audit']['tests'],
        policy='bounded_unit_readiness_v1',controller='memory_selected_unit_terrain_handoff_v3',
        readiness=dict(policy='bounded_unit_readiness_v1',enabled=True,pass_seconds=1.2,stall_seconds=30,
            poll_seconds=.15,no_input_while_waiting=True,replay=replay),
        expansion_policy='early_four_cities_v2',experimental_identity_reuse=False,
        experimental_shorter_key_timing=False,learned_defense='off',server_deployed=False,
        source_sha256={name:digest(ROOT/name) for name in ('civbot.py','gamestate.py','unit_readiness.py',
            'unit_selection.py','quick_selection.py','expansion_policy.py','production.py','winio.py','confirmation_guard.py','diplomacy.py')})
    target=ROOT/'build/unit-readiness-candidate.json'
    temporary=target.with_suffix('.tmp');temporary.write_text(json.dumps(release,indent=2));temporary.replace(target)
    (ROOT/'build'/f"unit-readiness-candidate-{basic['version']}.json").write_text(json.dumps(release,indent=2))
    print(json.dumps(dict(version=basic['version'],candidate=str(target),manifest_verified=True,zip_verified=True,
        live_waits=replay['waits'],inputs_during_wait=0,tests=release['regression_tests'])))


if __name__=='__main__':main()
