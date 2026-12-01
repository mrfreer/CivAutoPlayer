import unittest
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from tools.gameplay_scorecard import score, comparison, CLOCK


def fixture(counts, horizon=None):
    horizon = len(counts)-1 if horizon is None else horizon
    events = [dict(type='comparison_start_verified', native_turn=2)]
    for t, n in enumerate(counts):
        events.append(dict(type='observation', periodic=True, observation=dict(
            native_turn=t+2, clock=dict(version=CLOCK, origin_native_turn=2,
                native_turn=t+2, elapsed_turns=t),
            metrics=dict(cities=n, population=n*2, techs=t, disorder_cities=0))))
    summary = dict(reason='turn_limit', completed_turns=horizon, counts={},
        turn_accounting=CLOCK, horizon_exact=True, final_observation_at_boundary=True,
        game_clock=dict(origin_native_turn=2, native_turn=2+horizon, elapsed_turns=horizon))
    meta = dict(turn_limit=horizon, turn_accounting=CLOCK)
    return events, summary, meta


class GameplayScorecardTests(unittest.TestCase):
    def test_left_boundary_sum_not_final_or_peak_cities(self):
        e,s,m=fixture([1,2,4,9])
        r=score(e,s,m,3)
        self.assertTrue(r['valid']);self.assertEqual(r['city_turns'],7)
        self.assertEqual(r['checkpoints']['3']['metrics']['cities'],9)

    def test_early_expansion_beats_equal_final_expansion(self):
        early=score(*fixture([1,3,3,3]),3)
        late=score(*fixture([1,1,1,3]),3)
        self.assertGreater(early['city_turns'],late['city_turns'])

    def test_missing_turn_is_unknown_not_interpolated(self):
        e,s,m=fixture([1,2,4,9]);del e[2]
        r=score(e,s,m,3)
        self.assertFalse(r['valid']);self.assertIsNone(r['city_turns'])
        self.assertEqual(r['missing_ticks'],[1])

    def test_duplicate_and_nonperiodic_do_not_multiply_score(self):
        e,s,m=fixture([1,2,4,9]);e.insert(2,dict(e[1]))
        extra=dict(e[1],periodic=False);extra['observation']=dict(extra['observation'],metrics=dict(cities=999,population=999,techs=999,disorder_cities=0));e.insert(2,extra)
        self.assertEqual(score(e,s,m,3)['city_turns'],7)

    def test_confirmed_defeat_zeroes_only_remaining_horizon(self):
        e,s,m=fixture([1,2,0],5)
        s.update(reason='defeat',completed_turns=2,horizon_exact=False,
            game_clock=dict(origin_native_turn=2,native_turn=4,elapsed_turns=2),
            defeat_evidence=dict(kind='repeated_memory_elimination',observations=2,cities=0,units=0))
        r=score(e,s,m,5)
        self.assertTrue(r['valid']);self.assertEqual(r['city_turns'],3)
        self.assertFalse(r['survived_horizon'])
        self.assertEqual(r['checkpoints']['5']['status'],'defeated')
        del e[2]
        self.assertIsNone(score(e,s,m,5)['city_turns'])

    def test_technical_failure_and_unknown_defeat_never_become_losses(self):
        for reason in ('user_stop','unrecognized_scene','defeat'):
            e,s,m=fixture([1,2,4,9]);s['reason']=reason
            r=score(e,s,m,3)
            self.assertFalse(r['valid']);self.assertIsNone(r['city_turns'])
            self.assertIsNone(r['defeat_tick'])

    def test_boundary_missing_nonexact_or_errors_invalidate(self):
        for change in ('missing','nonexact','error'):
            e,s,m=fixture([1,2,4,9])
            if change=='missing':e.pop()
            elif change=='nonexact':s['horizon_exact']=False
            else:s['counts']['control_error']=1
            self.assertFalse(score(e,s,m,3)['valid'])

    def test_legacy_or_inconsistent_clocks_not_scored(self):
        e,s,m=fixture([1,2,4,9]);e[2]['observation']['clock']['elapsed_turns']=9
        self.assertFalse(score(e,s,m,3)['valid'])

    def test_paired_pipeline_rejects_changed_inputs_and_preserves_technical_results(self):
        with TemporaryDirectory(dir=Path(__file__).resolve().parent/'build') as temporary:
            root=Path(temporary)
            jobs=[dict(job_id='s-'+arm,start_id='s',replica=arm,seed=1) for arm in 'AB']
            (root/'plan.json').write_text(json.dumps(dict(starts=[dict(start_id='s')],jobs=jobs)))
            for arm,counts in [('A',[1,1,1,2]),('B',[1,2,2,2])]:
                folder=root/'jobs'/('s-'+arm);ep=folder/'attempt/episodes/e';ep.mkdir(parents=True)
                e,s,m=fixture(counts);e[0]['state_sha256']='same'
                (ep/'events.jsonl').write_text('\n'.join(map(json.dumps,e)))
                (ep/'summary.json').write_text(json.dumps(s));(ep/'metadata.json').write_text(json.dumps(m))
                (folder/'result.json').write_text(json.dumps(dict(outcome='horizon')))
                context={k:'same' for k in ('save_sha256','map_sha256','glyphs_sha256','bot_sha256',
                    'game_assets_sha256','dosbox_sha256','base_config_sha256','bot_seed','profile')}
                (folder/'context.json').write_text(json.dumps(context))
            r=comparison(root,3)
            self.assertTrue(r['pilot_passed']);self.assertEqual(r['median_city_turn_delta'],2)
            context['glyphs_sha256']='different'
            (root/'jobs/s-B/context.json').write_text(json.dumps(context))
            self.assertFalse(comparison(root,3)['pairs'][0]['matched'])
            (root/'jobs/s-B/result.json').write_text(json.dumps(dict(outcome='technical_failure')))
            r=comparison(root,3)
            self.assertFalse(r['runs'][1]['score']['valid'])
            self.assertIsNone(r['runs'][1]['score']['city_turns'])
        e,s,m=fixture([1,2,4,9]);s['turn_accounting']='legacy'
        self.assertFalse(score(e,s,m,3)['valid'])


if __name__=='__main__':unittest.main()
