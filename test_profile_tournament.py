import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
from tools.run_profile_tournament import schedule, rank, PROFILES, run_job, paired_effects
import paired_comparison as paired


def row(profile, m=1, points=100, valid=True, fingerprint='same', phase='main'):
    return dict(profile=profile,map=m,phase=phase,fingerprint=fingerprint,
                score=dict(valid=valid,city_turns=points if valid else None,survived_horizon=True))


class TournamentTests(unittest.TestCase):
    def test_retired_berzerker_is_not_scheduled_or_selectable(self):
        import bot_profiles
        import worker_agent
        self.assertNotIn('berzerker',bot_profiles.NAMES)
        self.assertNotIn('berzerker',worker_agent.PROFILES)
        self.assertTrue(all(j['profile']!='berzerker' for j in schedule(maps=30)))

    def test_thirty_map_batch_has_180_matched_games_and_requires_all_maps(self):
        jobs=[j for j in schedule(maps=30) if j['phase']=='main']
        self.assertEqual(len(jobs),180)
        self.assertEqual(len({j['id'] for j in jobs}),180)
        for m in range(1,31):
            group=[j for j in jobs if j['map']==m]
            self.assertEqual({j['profile'] for j in group},set(PROFILES))
            self.assertEqual(len({j['seed'] for j in group}),1)
        rows=[row(p,m) for m in range(1,31) for p in PROFILES]
        self.assertFalse(rank(rows,expected_maps=30)['provisional'])
        self.assertTrue(rank(rows[:-1],expected_maps=30)['provisional'])

    def test_paired_effects_match_maps_and_ignore_pilots(self):
        rows=[row(p,m,points=m*100+(10 if p=='builder' else 0)) for m in (1,2,3) for p in PROFILES]
        rows.append(row('builder',points=9999,phase='pilot'))
        result=paired_effects(rows,[1,2,3])
        builder=next(r for r in result['comparisons'] if r['profile']=='builder')
        self.assertEqual(builder['differences'],[10,10,10])
        self.assertEqual(builder['bootstrap_95_interval'],[10,10])
        self.assertEqual(builder['wins'],3)

    def test_every_profile_gets_identical_maps_and_seeds(self):
        jobs=schedule();main=[j for j in jobs if j['phase']=='main']
        self.assertEqual(len(main),24)
        self.assertEqual(len({j['id'] for j in jobs}),26)
        for m in range(1,5):
            group=[j for j in main if j['map']==m]
            self.assertEqual({j['profile'] for j in group},set(PROFILES))
            self.assertEqual(len({j['seed'] for j in group}),1)
            self.assertEqual({j['horizon'] for j in group},{150})
        self.assertEqual({j['profile'] for j in jobs[:2]},{'standard','surprise-attack'})
        self.assertNotEqual(main[0]['profile'],main[6]['profile'])

    def test_no_ranking_when_one_bot_is_missing(self):
        result=rank([row(p) for p in PROFILES[:-1]])
        self.assertEqual(result['common_maps'],[])
        self.assertTrue(all(r['rank'] is None for r in result['ranking']))

    def test_technical_failure_does_not_become_a_loss_or_zero_score(self):
        rows=[row(p) for p in PROFILES]+[row(p,2,999,valid=p!='surprise-attack') for p in PROFILES]
        result=rank(rows)
        self.assertEqual(result['common_maps'],[1])
        self.assertTrue(all(r['mean_city_turns']==100 for r in result['ranking']))

    def test_mismatched_loaded_state_invalidates_map(self):
        rows=[row(p,fingerprint='different' if p=='science' else 'same') for p in PROFILES]
        self.assertEqual(rank(rows)['common_maps'],[])

    def test_pilots_do_not_inflate_scores_and_ties_share_rank(self):
        rows=[row(p,points=200 if p in ('standard','science') else 100) for p in PROFILES]
        rows.append(row('surprise-attack',points=9999,phase='pilot'))
        result={r['profile']:r for r in rank(rows)['ranking']}
        self.assertEqual(result['standard']['rank'],1)
        self.assertEqual(result['science']['rank'],1)
        self.assertEqual(result['surprise-attack']['rank'],3)
        self.assertEqual(result['surprise-attack']['mean_city_turns'],100)

    def test_four_complete_maps_needed_for_nonprovisional_ranking(self):
        rows=[row(p,m) for m in range(1,5) for p in PROFILES]
        self.assertFalse(rank(rows)['provisional'])
        self.assertTrue(rank(rows[:-1])['provisional'])

    def test_job_uses_private_copies_exact_seed_and_shared_deadline(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent/'build') as tmp:
            root=Path(tmp);assets=root/'assets';(assets/'game').mkdir(parents=True)
            (assets/'game/CIV.EXE').write_bytes(b'fake game')
            (assets/'glyphs.json').write_text('{}')
            start=root/'starts/map-01';start.mkdir(parents=True)
            (start/'CIVIL0.SVE').write_bytes(b'fake save');(start/'CIVIL0.MAP').write_bytes(b'fake map')
            job=schedule()[0]
            plan=dict(id='test',jobs=[job],starts=[dict(save_sha256=paired.digest(start/'CIVIL0.SVE'),
                map_sha256=paired.digest(start/'CIVIL0.MAP'))],deadline=123456,environment={'TEST_ONLY':'yes'})
            for k in ('bot_sha256','glyphs_sha256','game_assets_sha256','dosbox_sha256','base_config_sha256'):plan[k]='test'
            paired.write(root/'plan.json',plan)
            def attempt(args,folder,index):
                self.assertEqual(args.batch_deadline,123456)
                self.assertEqual(args.seed+index,job['seed'])
                self.assertEqual(args.stop,root/'STOP')
                self.assertEqual(args.turns,10)
                self.assertEqual(args.bot_profile,'standard')
                self.assertEqual(args.bot_environment['TEST_ONLY'],'yes')
                self.assertNotEqual(args.game_dir,assets/'game')
                self.assertEqual((args.game_dir/'CIVIL0.SVE').read_bytes(),b'fake save')
                (args.game_dir/'CIV.EXE').write_bytes(b'changed private copy')
                return dict(outcome='horizon',reason='turn_limit')
            with patch('tools.run_profile_tournament.batch.run_attempt',side_effect=attempt):
                run_job(root,job['id'])
                with self.assertRaisesRegex(RuntimeError,'overwritten'):run_job(root,job['id'])
            self.assertEqual((assets/'game/CIV.EXE').read_bytes(),b'fake game')


if __name__=='__main__':unittest.main()
