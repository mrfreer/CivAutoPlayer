import unittest
from types import SimpleNamespace
from unittest.mock import Mock
import monarchy_trial as trial


class MonarchyEconomyTests(unittest.TestCase):
    def test_fixed_delay_requires_fifteen_turns_even_when_ready(self):
        self.assertFalse(trial.permits(trial.DELAY_VARIANT,54,54,True))
        self.assertFalse(trial.permits(trial.DELAY_VARIANT,68,54,True))
        self.assertTrue(trial.permits(trial.DELAY_VARIANT,69,54,False))
        self.assertTrue(trial.permits('control',54,54,False))
        self.assertFalse(trial.permits(trial.VARIANT,69,54,False))

    def state(self,food,shields,size=3,production=0,units=None,expected=None):
        city=dict(id=1,name='Rome',x=4,y=5,size=size,production=production,
                  food=food,shields=shields,disorder=False)
        if units is None:units=[dict(id=i,type='Phalanx',home=1) for i in (1,2)]
        state=SimpleNamespace(cities=lambda me:[city],units=lambda me:units,
                              short=lambda name,me:len(units) if expected is None else expected)
        return state,city

    def test_requires_stable_samples_then_covers_extra_support(self):
        economy=trial.Economy()
        for turn in (1,2,3):
            state,_=self.state(turn*3,turn*4)
            r=economy.review(state,1,turn)
            self.assertEqual(r['ready'],turn==3)
        c=r['cities'][0]
        self.assertEqual(c['additional_shield_support_estimate'],2)
        self.assertEqual(c['shields_after_estimate'],2)

    def test_duplicate_planning_does_not_invent_economic_samples(self):
        economy=trial.Economy();state,_=self.state(10,10)
        for _ in range(10):r=economy.review(state,1,1)
        self.assertFalse(r['ready']);self.assertEqual(r['cities'][0]['food_samples'],0)

    def test_settler_food_and_shield_costs_can_block_switch(self):
        units=[dict(id=1,type='Phalanx',home=1),dict(id=2,type='Settlers',home=1)]
        economy=trial.Economy()
        for t in (1,2,3):state,_=self.state(t,t*4,units=units);r=economy.review(state,1,t)
        self.assertFalse(r['ready']);self.assertIn('food_margin',r['cities'][0]['reasons'])
        self.assertEqual(r['cities'][0]['additional_settler_food'],1)

    def test_no_credit_for_hypothetical_tile_gains(self):
        economy=trial.Economy()
        for t in (1,2,3):state,_=self.state(t*3,t*2);r=economy.review(state,1,t)
        self.assertFalse(r['ready']);self.assertEqual(r['credited_tile_gain'],0)
        self.assertIn('shield_margin',r['cities'][0]['reasons'])

    def test_growth_completion_and_roster_changes_are_not_income(self):
        for change in ('size','production','units'):
            economy=trial.Economy();state,_=self.state(10,10);economy.observe(state,1,1)
            kw={'size':4} if change=='size' else {'production':2} if change=='production' else {'units':[]}
            state,_=self.state(20,20,**kw);r=economy.review(state,1,2)
            self.assertFalse(r['ready']);self.assertEqual(r['cities'][0]['shield_samples'],0)

    def test_threat_disorder_or_incomplete_roster_blocks_otherwise_ready_city(self):
        for condition in ('threat','disorder','roster'):
            economy=trial.Economy()
            for t in (1,2,3):
                state,city=self.state(t*3,t*4,expected=4 if condition=='roster' else None)
                if condition=='disorder' and t==3:city['disorder']=True
                r=economy.review(state,1,t,[1] if condition=='threat' else [])
            self.assertFalse(r['ready'])

    def test_every_city_must_pass_and_city_slot_reuse_cannot_inherit_history(self):
        economy=trial.Economy()
        for t in (1,2,3):state,city=self.state(t*3,t*4);economy.observe(state,1,t)
        other=dict(city,id=2,x=8,name='York')
        state.cities=lambda me:[city,other]
        self.assertFalse(economy.review(state,1,3)['ready'])
        city['x']=12;state.cities=lambda me:[city]
        self.assertFalse(economy.review(state,1,4)['ready'])

    def test_summary_counts_actual_governments_and_labels_loss_uncertainty(self):
        events=[]
        for t,government in enumerate(('Despotism','Anarchy','Monarchy'),1):
            state,city=self.state(t*3,t*4)
            observation=dict(cities=[city],units=state.units(1),techs=['Monarchy'],gold=20,government=government)
            events.append(dict(type='observation',turn=t,observation=observation))
        events.append(dict(type='suspected_upkeep_loss',turn=3))
        s=trial.summarize(events,3)
        self.assertEqual(s['monarchy_known_turn'],1);self.assertEqual(s['monarchy_turn'],3)
        self.assertEqual(s['anarchy_turns'],1);self.assertEqual(s['suspected_upkeep_losses'],1)

    def test_only_delayed_arm_gates_revolution_and_both_keep_processing_turns(self):
        from civbot import Bot
        for variant,ready,want in (('control',False,True),(trial.VARIANT,False,False),(trial.VARIANT,True,True),(trial.DELAY_VARIANT,True,False)):
            b=Bot.__new__(Bot);s,_=self.state(10,10)
            s.techs=lambda me:['Monarchy'];s.government=lambda me:'Despotism'
            b.turns_seen={1};b.state_checked_turn=1;b.verify_rates_from_memory=Mock()
            b.options_done=True;b.snap=Mock(return_value=s);b.my_civ=Mock(return_value=1)
            b.monarchy_known=False;b.revolution_done=False;b.monarchy_experiment=True
            b.experiment_variant=variant;b.monarchy_economy=SimpleNamespace(review=Mock(return_value=dict(ready=ready,cities=[])))
            b.threats=Mock(return_value=[]);b.recorder=Mock();b.security_actions=Mock(return_value=False)
            b.game_menu=Mock(return_value=True);b.tax=None;b.tax_initialised=3;b.lux=0
            b.funds_low=False;b.last_disorder_turn=0
            b.disorder_seen=False;b.defense_due=False;b.open_campaign_roster=Mock(return_value=False)
            self.assertEqual(b.empire_actions(None),want)
            self.assertEqual(b.game_menu.called,want)
            self.assertEqual(b.revolution_done,want)
