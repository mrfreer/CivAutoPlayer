import unittest
import bot_profiles
import production
import test_counterattack
import strategy
from unittest.mock import Mock,patch
from types import SimpleNamespace
from civbot import Bot


class ProfileTests(unittest.TestCase):
    def test_committed_aggressive_campaign_waits_for_missing_early_founder(self):
        context=test_counterattack.CounterattackTests().context(bot_profile='army-aggressive',
            campaign_role='attacker',campaign_garrison_target=1,dedicated_defenders=1,
            defenders=1,modern=1,capital=False,n_cities=3,free_sites=5,threatened=False)
        names=['Phalanx','Catapult','Settlers','Temple']
        self.assertEqual(production.choose_by_rules(names,context),'Settlers')
        context['n_cities']=4
        self.assertEqual(production.choose_by_rules(names,context),'Catapult')
        context['defenders']=0
        self.assertEqual(production.choose_by_rules(names,context),'Phalanx')
        context.update(defenders=1,disorder=True)
        self.assertEqual(production.choose_by_rules(names,context),'Temple')

    def test_aggressive_raid_keeps_a_strong_guard_and_preserves_capital_and_threat_rules(self):
        city=dict(name='Birmingham',disorder=False)
        units=[dict(id=1,type='Militia',defence=1),dict(id=2,type='Phalanx',defence=2)]
        choose=lambda profile='army-aggressive',power=0:bot_profiles.aggressive_guard(profile,city,'Rome',units,power)
        self.assertEqual(choose(),2)
        self.assertIsNone(choose('balanced'))
        self.assertIsNone(choose(power=6))
        city['name']='Rome';self.assertIsNone(choose())
        city.update(name='Birmingham',disorder=True);self.assertIsNone(choose())
        city['disorder']=False;units.pop();self.assertEqual(choose(),1)
        self.assertIsNone(choose(power=1))

    def test_capture_priority_can_start_war_and_retask_scouts_without_breaking_peace(self):
        relations=lambda me,c:dict(war=c==2,peace=c==3)
        self.assertIn(4,bot_profiles.campaign_hostile('army-aggressive',1,relations))
        self.assertNotIn(3,bot_profiles.campaign_hostile('army-aggressive',1,relations))
        self.assertEqual(bot_profiles.campaign_hostile('balanced',1,relations),{0,2})
        self.assertEqual(bot_profiles.campaign_exclusions('army-aggressive',{1,2},{2,3}),{1,2,3})
        self.assertEqual(bot_profiles.campaign_exclusions('balanced',{1,2},{3}),{1,2,3})

    def test_science_builds_research_after_shared_defense(self):
        base=test_counterattack.CounterattackTests().context(threatened=False,campaign_role='attacker',free_sites=3,n_cities=4,size=4,defenders=2,modern=2,dedicated_defenders=2)
        context=bot_profiles.production_context('science',base)
        self.assertIsNone(context['campaign_role'])
        self.assertEqual(production.choose_by_rules(['Phalanx','Catapult','Settlers','Library'],context),'Library')
        self.assertEqual(production.choose_by_rules(['Library','Apollo Program'],context),'Apollo Program')
        self.assertEqual(production.choose_by_rules(['Library','SS Structural'],context),'SS Structural')
        context.update(defenders=0,threatened=True)
        self.assertEqual(production.choose_by_rules(['Library','Phalanx'],context),'Phalanx')

    def test_science_research_differs_and_campaigns_wait_for_economy(self):
        with patch('strategy._prereqs',return_value={}):
            self.assertEqual(strategy.pick_tech(['Gunpowder','Writing'],'science'),'Writing')
            self.assertEqual(strategy.pick_tech(['Gunpowder','Writing']),'Gunpowder')
        bot=Bot.__new__(Bot);bot.bot_profile='science';bot.state=None
        self.assertIsNone(bot.refresh_campaign(object(),1))

    def test_rate_changes_require_observed_confirmation_and_failed_retry_cooldown(self):
        bot=Bot.__new__(Bot);bot.my_civ=Mock(return_value=1);bot.recorder=Mock()
        bot.tax_pending=None;bot.lux_pending=10
        bot.snap=Mock(return_value=SimpleNamespace(tax_rate=lambda me:20,science_rate=lambda me:60))
        bot.verify_rates_from_memory(5)
        self.assertEqual(bot.lux,20);self.assertEqual(bot.rate_retry_after['lux'],8)
        self.assertFalse(bot.recorder.event.call_args.kwargs['verified'])
        bot.lux_pending=10;bot.snap.return_value.science_rate=lambda me:70
        bot.verify_rates_from_memory(8)
        self.assertEqual(bot.lux,10);self.assertIsNone(bot.lux_pending)
        self.assertTrue(bot.recorder.event.call_args.kwargs['verified'])
    def test_distinct_production_with_shared_defense(self):
        base=test_counterattack.CounterattackTests().context(threatened=False,campaign_role='attacker',free_sites=3,n_cities=4)
        names=['Phalanx','Catapult','Settlers','Library']
        army=bot_profiles.production_context('army-aggressive',base)
        builder=bot_profiles.production_context('builder',base)
        self.assertEqual(production.choose_by_rules(names,army),'Catapult')
        self.assertEqual(production.choose_by_rules(names,builder),'Settlers')
        for profile in ('army-aggressive','builder','balanced'):
            danger=dict(base,defenders=0,dedicated_defenders=0,threatened=True)
            self.assertEqual(production.choose_by_rules(names,bot_profiles.production_context(profile,danger)),'Phalanx')
        self.assertEqual(base['campaign_role'],'attacker')

    def test_builder_needs_readable_state_for_campaign(self):
        b=Bot.__new__(Bot);b.bot_profile='builder';b.state=None
        self.assertIsNone(b.refresh_campaign(object(),1))

    def test_every_personality_can_campaign_but_army_starts_without_economy_gate(self):
        cities=[dict(size=3,disorder=False) for _ in range(3)]
        for profile in bot_profiles.NAMES:
            self.assertTrue(bot_profiles.campaign_allowed(profile,cities,30))
        for profile in ('builder','science','balanced'):
            self.assertFalse(bot_profiles.campaign_allowed(profile,cities[:1],0))
            base=test_counterattack.CounterattackTests().context(threatened=False,
                campaign_role='attacker',campaign_economy_ready=True,free_sites=0,
                n_cities=4,size=4,defenders=3,modern=3,dedicated_defenders=3)
            context=bot_profiles.production_context(profile,base)
            self.assertEqual(context['campaign_role'],'attacker')
            self.assertEqual(production.choose_by_rules(['Phalanx','Catapult','Library'],context),'Catapult')
        self.assertTrue(bot_profiles.campaign_allowed('army-aggressive',cities[:1],0))

    def test_aggressive_opening_prepares_attacker_once_founder_is_committed(self):
        base=test_counterattack.CounterattackTests().context(bot_profile='army-aggressive',
            threatened=False,n_cities=1,size=3,defenders=1,modern=1,
            dedicated_defenders=1,supported=1,cap=4,free_sites=5,counterattackers=0)
        names=['Phalanx','Catapult','Settlers','Temple']
        self.assertEqual(production.choose_by_rules(names,base),'Settlers')
        base.update(settlers=1,founders=1,free_sites=1)
        self.assertEqual(production.choose_by_rules(names,base),'Catapult')
        for change in (dict(counterattackers=1),dict(supported=3),dict(defenders=0,dedicated_defenders=0),dict(disorder=True)):
            self.assertNotEqual(production.choose_by_rules(names,dict(base,**change)),'Catapult')
        with patch('strategy._prereqs',return_value={}):
            self.assertEqual(strategy.pick_tech(['Mathematics','Monarchy'],'army-aggressive'),'Mathematics')
            self.assertEqual(strategy.pick_tech(['Mathematics','Bronze Working'],'army-aggressive'),'Bronze Working')

    def test_live_aggressive_science_menu_does_not_override_siege_with_monarchy(self):
        bot=Bot.__new__(Bot)
        bot.bot_profile='army-aggressive';bot.brain=None;bot.researching=None
        bot.want_revolution=False;bot.lux_pending=None;bot.tax_pending=None
        bot.handle_danger=Mock(return_value=False)
        bot.choose_production=Mock(return_value=False)
        bot.handle_government=Mock(return_value=False)
        bot.strategist=SimpleNamespace(plan={'research_goal':'Monarchy'})
        bot.select_item=Mock()
        rows=[('Mathematics',20,20),('Monarchy',28,20)]
        with patch('civbot.menus.read_science_menu',return_value=('Science',rows)),patch('strategy._prereqs',return_value={}):
            self.assertTrue(bot.handle_menus(object()))
        self.assertEqual(bot.researching,'Mathematics')
        self.assertEqual(bot.select_item.call_args.args[2],'Mathematics')

    def test_balanced_economy_gate(self):
        cities=[dict(size=3,disorder=False) for _ in range(3)]
        self.assertTrue(bot_profiles.campaign_ready(cities,30))
        self.assertFalse(bot_profiles.campaign_ready(cities[:2],30))
        self.assertFalse(bot_profiles.campaign_ready(cities,29))
        cities[0]['disorder']=True
        self.assertFalse(bot_profiles.campaign_ready(cities,30))
        cities[0].update(disorder=False,size=2)
        self.assertFalse(bot_profiles.campaign_ready(cities,30))

    def test_balanced_builds_then_arms(self):
        base=test_counterattack.CounterattackTests().context(threatened=False,campaign_role='attacker',free_sites=3,n_cities=4)
        names=['Phalanx','Catapult','Settlers','Library']
        for ready,expected in [(False,'Settlers'),(True,'Catapult')]:
            c=bot_profiles.production_context('balanced',dict(base,campaign_economy_ready=ready))
            self.assertEqual(production.choose_by_rules(names,c),expected)
