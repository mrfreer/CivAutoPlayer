import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import bot_profiles
import surprise_attack as surprise
from tools.surprise_diagnostics import eligibility_report
import worker_agent
from civbot import Bot


class SurpriseAttackTests(unittest.TestCase):
    def test_real_treaty_warning_exposes_cancel_and_break_with_correct_highlight(self):
        from test_menus import screen
        import production
        frame=screen('surprise_treaty_prompt')
        menu=surprise.treaty_menu(frame)
        self.assertEqual([r[0] for r in menu[1]],['Cancel action','Break treaty'])
        self.assertEqual(production.highlighted_item(frame,menu[1]),0)

    def test_eligibility_audit_explains_missing_peace_and_hidden_cities(self):
        s=self.state()
        report=eligibility_report(s,1,lambda a,b:1)
        rival=next(r for r in report['rivals'] if r['rival']==2)
        self.assertTrue(rival['eligible']);self.assertEqual(len(report['adjacent_peaceful_targets']),1)
        s.diplomacy=lambda *a:dict(peace=False);s.explored=lambda *a:False
        rival=next(r for r in eligibility_report(s,1,lambda a,b:1)['rivals'] if r['rival']==2)
        self.assertEqual(rival['reasons'],['no_signed_peace','no_explored_rival_city'])

    def test_scenario_edits_only_reciprocal_treaty_words_in_copy(self):
        import struct
        from tools.surprise_mechanism_test import peace_fixture
        table=bytes(range(128));source=b'prefix'+table+b'suffix'
        changed,patches=peace_fixture(source,table,1,4)
        expected={p['offset'] for p in patches}|{p['offset']+1 for p in patches}
        self.assertTrue({i for i,(a,b) in enumerate(zip(source,changed)) if a!=b}<=expected)
        for p in patches:
            flags=struct.unpack_from('<H',changed,p['offset'])[0]
            self.assertTrue(flags&2);self.assertFalse(flags&1)
        self.assertEqual(source,b'prefix'+table+b'suffix')
        with self.assertRaises(ValueError):peace_fixture(source+table,table,1,4)

    def test_adjacent_staging_changes_only_existing_unit_coordinates(self):
        from tools.surprise_mechanism_test import stage_attacker
        units=bytearray(8*128*12);at=(128+12)*12;units[at+3]=8;units[at+1:at+3]=bytes((48,29))
        original=b'prefix'+bytes(units)+b'suffix'
        staged,patch=stage_attacker(original,bytes(units),1,12,(50,34))
        self.assertEqual(patch['before'],[48,29]);self.assertEqual(patch['after'],[50,34])
        self.assertEqual([i for i,(a,b) in enumerate(zip(original,staged)) if a!=b],[6+at+1,6+at+2])

    def test_repeat_planning_does_not_reroll_declined_opportunity_or_other_rival(self):
        p=surprise.Policy(42)
        with patch('surprise_attack.random.Random') as rng:
            rng.return_value.random.return_value=.9
            self.assertEqual(p.update(1,10,{2,3},{2,3})[0],set())
            for t in (10,11,49):
                self.assertEqual(p.update(1,t,{2,3},{2,3}),(set(),[]))
            self.assertEqual(rng.call_count,1)
            p.update(1,50,{2,3},{2,3})
            self.assertEqual(rng.call_count,2)

    def test_authorization_expires_and_peace_is_usually_kept(self):
        p=surprise.Policy(42)
        with patch('surprise_attack.random.Random') as rng:
            rng.return_value.random.return_value=.1
            targets,events=p.update(1,10,{2},{2})
            self.assertEqual(targets,{2});self.assertTrue(events[0]['authorized'])
            self.assertEqual(p.update(1,29,{2},{2})[0],{2})
            self.assertEqual(p.update(1,30,{2},{2})[0],set())
            self.assertEqual(rng.call_count,1)
        outcomes=[surprise.Policy(seed).update(1,10,{2},{2})[1][0]['authorized'] for seed in range(100)]
        self.assertIn(True,outcomes);self.assertGreater(outcomes.count(False),outcomes.count(True))

    def test_seed_reproduces_decisions(self):
        self.assertEqual(surprise.Policy(82).update(1,5,{2},{2}),surprise.Policy(82).update(1,5,{2},{2}))

    def test_existing_profiles_never_treat_peace_as_hostile(self):
        relations=lambda me,c:dict(peace=c==2,war=c==3)
        for profile in bot_profiles.NAMES:
            if profile not in (surprise.PROFILE,'berzerker'):
                self.assertNotIn(2,bot_profiles.campaign_hostile(profile,1,relations,{2}))
        self.assertNotIn(2,bot_profiles.campaign_hostile(surprise.PROFILE,1,relations))
        self.assertIn(2,bot_profiles.campaign_hostile(surprise.PROFILE,1,relations,{2}))

    def state(self):
        self.unit=dict(id=7,civ=1,x=10,y=10,moves=1,type='Catapult',attack=6)
        self.city=dict(id=1,owner=2,x=11,y=10)
        return SimpleNamespace(units=lambda civ=None:[self.unit] if civ in (None,1) else [],
            cities=lambda:[self.city],explored=lambda *a:True,diplomacy=lambda *a:dict(peace=True))

    def test_eligibility_requires_known_city_and_existing_nearby_attackers(self):
        s=self.state()
        self.assertEqual(surprise.eligible_rivals(s,1,lambda a,b:1),{2})
        s.explored=lambda *a:False
        self.assertFalse(surprise.eligible_rivals(s,1,lambda a,b:1))
        s.explored=lambda *a:True;self.unit['attack']=1
        self.assertFalse(surprise.eligible_rivals(s,1,lambda a,b:1))

    def make_bot(self):
        s=self.state();b=Bot.__new__(Bot);b.bot_profile=surprise.PROFILE;b.turns_seen={1}
        b.snap=Mock(return_value=s);b.my_civ=Mock(return_value=1)
        b.surprise_policy=surprise.Policy(42);b.surprise_policy.authorized={2:21}
        b.surprise_order=surprise.order_context(s,1,7,(10,10),(11,10),1,{2})
        b.select_item=Mock(return_value=True);b.recorder=Mock()
        return b,s

    def test_verified_offensive_context_selects_break_option_once(self):
        b,s=self.make_bot()
        with patch('surprise_attack.treaty_menu',return_value=('Treaty',[('Cancel action',100,50),('Break treaty',108,50)])):
            self.assertTrue(b.handle_surprise_treaty(object()))
            self.assertFalse(b.handle_surprise_treaty(object()))
        self.assertEqual(b.select_item.call_args.args[2],'Break treaty')
        self.assertEqual(b.recorder.event.call_args.args[0],'surprise_treaty_break_order')

    def test_civilian_stale_target_or_expired_authorization_cannot_break_treaty(self):
        for case in ('civilian','moved','owner','expired','profile','turn','unknown_menu'):
            b,s=self.make_bot()
            if case=='civilian':self.unit.update(type='Settlers',attack=0)
            if case=='moved':self.unit['x']=9
            if case=='owner':self.city['owner']=3
            if case=='expired':b.surprise_policy.authorized={2:1}
            if case=='profile':b.bot_profile='army-aggressive'
            if case=='turn':b.turns_seen={1,2}
            with patch('surprise_attack.treaty_menu',return_value=None if case=='unknown_menu' else ('Treaty',[])):
                self.assertFalse(b.handle_surprise_treaty(object()),case)
            b.select_item.assert_not_called()

    def test_surprise_is_available_but_not_in_ordinary_mixed_pool(self):
        self.assertEqual(worker_agent.plan(surprise.PROFILE,2),[surprise.PROFILE]*2)
        self.assertNotIn(surprise.PROFILE,worker_agent.plan('mixed',12))

    def test_planner_authorization_is_logged_and_feeds_campaign_hostility(self):
        b,s=self.make_bot();b.surprise_policy=surprise.Policy(42)
        with patch('surprise_attack.random.Random') as rng:
            rng.return_value.random.return_value=.1
            self.assertIn(2,b.campaign_hostiles(s,1))
        self.assertEqual(b.recorder.event.call_args.args[0],'surprise_attack_opportunity')


if __name__=='__main__':unittest.main()
