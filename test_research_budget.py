import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
import unittest
import paired_comparison
import research_budget as budget
from civbot import Bot


class ResearchBudgetTests(unittest.TestCase):
    def choose(self,**kw):
        return budget.choose(**dict(dict(tax=40,lux=60,gold=491,funds_low=False,rioting=True,quiet_turns=0),**kw))

    def test_seven_city_crisis_recovers_science_without_cutting_luxuries(self):
        first=self.choose();self.assertEqual((first['action'],first['target'],first['expected_science']),('tax',30,10))
        second=self.choose(tax=30)
        self.assertEqual((second['action'],second['target'],second['expected_science']),('tax',20,20))

    def test_treasury_warning_or_high_burn_blocks_tax_cut(self):
        for kw in (dict(funds_low=True),dict(gold=80),dict(burn=90)):
            self.assertIsNone(self.choose(**kw)['action'])

    def test_quiet_recovery_can_reduce_luxuries_without_reducing_revenue(self):
        pick=self.choose(gold=40,rioting=False,quiet_turns=3)
        self.assertEqual((pick['action'],pick['target']),('lux',50))
        self.assertIsNone(self.choose(gold=40,rioting=False,quiet_turns=2)['action'])

    def test_funded_science_and_invalid_memory_never_trigger(self):
        for kw in (dict(tax=20),dict(tax=45),dict(lux=80),dict(gold=-1)):
            self.assertIsNone(self.choose(**kw)['action'])

    def bot(self):
        b=Bot.__new__(Bot);b.funds_low=False;b.last_disorder_turn=0;b.recorder=Mock()
        b.game_menu=Mock(return_value=True)
        return b

    def state(self,tax=40,science=0,gold=491,riot=True):
        return SimpleNamespace(gold=lambda me:gold,tax_rate=lambda me:tax,
                               science_rate=lambda me:science,cities=lambda me:[dict(disorder=riot)])

    def test_one_menu_adjustment_per_turn_and_memory_verification(self):
        b=self.bot();s=self.state()
        self.assertTrue(b.recover_research_budget(None,s,1,5))
        self.assertEqual(b.tax_pending,30)
        self.assertFalse(b.recover_research_budget(None,s,1,5));b.game_menu.assert_called_once_with(None,'Tax Rate')
        b.snap=Mock(return_value=self.state(tax=30,science=10));b.my_civ=Mock(return_value=1);b.lux_pending=None
        b.verify_rates_from_memory(5)
        events=[c for c in b.recorder.event.call_args_list if c.args[0]=='research_budget_result']
        self.assertEqual(len(events),1);self.assertTrue(events[0].kwargs['verified'])
        self.assertEqual(events[0].kwargs['science_after'],10)

    def test_failed_rate_change_respects_existing_retry_cooldown(self):
        b=self.bot();b.rate_retry_after={'tax':8}
        self.assertFalse(b.recover_research_budget(None,self.state(),1,5))
        b.game_menu.assert_not_called()

    def test_recent_riot_does_not_become_an_immediate_quiet_period(self):
        b=self.bot();b.game_menu.return_value=False
        b.recover_research_budget(None,self.state(gold=30),1,10)
        b.recover_research_budget(None,self.state(gold=30,riot=False),1,11)
        b.game_menu.assert_not_called()
        b.recover_research_budget(None,self.state(gold=30,riot=False),1,13)
        b.game_menu.assert_called_once_with(None,'Luxuries Rate')

    def test_metrics_deduplicate_observations_and_do_not_count_past_horizon(self):
        def event(turn,science,gold,techs):
            return dict(type='observation',turn=turn,observation=dict(science=science,gold=gold,
                        techs=techs,cities=[dict(disorder=True)]))
        rows=[event(1,0,491,['A']),event(1,10,491,['A']),event(2,20,480,['A','B']),event(3,0,0,[])]
        m=budget.summarize(rows,2)
        self.assertEqual(m['observed_turns'],2);self.assertEqual(m['science_zero_turns'],0)
        self.assertEqual(m['mean_science'],15);self.assertEqual(m['technology_gain'],1)
        self.assertEqual(m['gold_min'],480);self.assertEqual(m['disorder_city_turns'],2)

    def test_baseline_does_not_call_treatment(self):
        for variant,want in [('control',False),('research_budget_recovery',True)]:
            b=self.bot();b.experiment_variant=variant;b.turns_seen={1};b.state_checked_turn=1
            b.verify_rates_from_memory=Mock();b.options_done=True;b.snap=Mock(return_value=SimpleNamespace(techs=lambda me:[],government=lambda me:'Monarchy'))
            b.my_civ=Mock(return_value=1);b.monarchy_known=False;b.revolution_done=True
            b.tax=None;b.tax_initialised=3;b.lux=0;b.disorder_seen=False;b.defense_due=False
            b.open_campaign_roster=Mock(return_value=False);b.recover_research_budget=Mock(return_value=True)
            b.security_actions=Mock(return_value=False)
            self.assertEqual(b.empire_actions(None),want)
            self.assertEqual(b.recover_research_budget.called,want)

    def test_comparison_changes_only_budget_variant_and_keeps_roads_profiles_matched(self):
        import tempfile
        with tempfile.TemporaryDirectory(dir='build') as tmp:
            root=Path(tmp);save=root/'original.SVE';save.write_bytes(b'x'*37856)
            save.with_suffix('.MAP').write_bytes(b'map')
            plan=paired_comparison.prepare(root/'paired',[save],60,variant_b='research_budget_recovery')
            self.assertEqual({j['variant'] for j in plan['jobs']},{'control','research_budget_recovery'})
            self.assertEqual({j['profile'] for j in plan['jobs']},{'balanced'})
            self.assertEqual({j['city_roads'] for j in plan['jobs']},{'early'})
            self.assertEqual(len({j['seed'] for j in plan['jobs']}),1)

    def test_report_compares_budget_over_common_completed_horizon(self):
        import tempfile
        with tempfile.TemporaryDirectory(dir='build') as tmp:
            root=Path(tmp);save=root/'original.SVE';save.write_bytes(b'x'*37856);save.with_suffix('.MAP').write_bytes(b'map')
            out=root/'paired';plan=paired_comparison.prepare(out,[save],10,variant_b='research_budget_recovery')
            for job in plan['jobs']:
                arm=job['replica'];end=5 if arm=='A' else 10
                folder=out/'jobs'/job['job_id']
                paired_comparison.write(folder/'result.json',dict(outcome='defeat' if arm=='A' else 'horizon',completed_turns=end,summary=dict(initial={},final={})))
                events=[dict(type='comparison_start_verified',state_sha256='matched')]
                for t in range(1,end+1):
                    events.append(dict(type='observation',turn=t,observation=dict(science=0 if arm=='A' else 20,
                        gold=100,techs=['A'] if t<=5 else ['A','B','C'],cities=[])))
                path=folder/'attempt/episodes/run/events.jsonl';path.parent.mkdir(parents=True)
                path.write_text(''.join(json.dumps(e)+'\n' for e in events))
            pair=paired_comparison.summarize(out,plan)['pairs'][0]
            self.assertTrue(pair['budget_comparison']['comparable'])
            self.assertEqual(pair['budget_comparison']['common_horizon'],5)
            self.assertEqual(pair['budget_comparison']['delta_B_minus_A']['technology_gain'],0)
            self.assertEqual(pair['budget_comparison']['delta_B_minus_A']['science_zero_turns'],-5)


if __name__=='__main__':unittest.main()
