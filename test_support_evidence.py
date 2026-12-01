import json,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
from civbot import Bot

class SupportEvidenceTests(unittest.TestCase):
    def test_recorded_athens_disappearances_do_not_invent_one_unit_capacity(self):
        data=json.loads((Path(__file__).parent/'tests/fixtures/athens-support-observations.json').read_text())
        bot=Bot.__new__(Bot);bot.prev_units={u['id']:u for u in data['before']['units']}
        bot.support_cap={};bot.turns_seen=set(range(58));bot.recorder=Mock()
        after=data['after'];snapshot=SimpleNamespace(units=lambda *a:after['units'],cities=lambda *a:after['cities'])
        bot.learn_support(snapshot,after['civ'])
        self.assertEqual(bot.support_cap,{})
        self.assertEqual(bot.unit_cap(after['cities'][0]),5)
        self.assertEqual(bot.recorder.event.call_count,2)
        for call in bot.recorder.event.call_args_list:
            self.assertEqual(call.args[0],'unit_loss_unattributed')
            self.assertFalse(call.kwargs['support_budget_changed'])

    def test_disappearance_preserves_preexisting_budget(self):
        u=dict(id=0,type='Militia',home=2,x=8,y=35,civ=6,attack=1)
        city=dict(id=2,name='Athens',x=8,y=35,size=4)
        bot=Bot.__new__(Bot);bot.prev_units={0:u};bot.support_cap={2:(3,4)}
        bot.turns_seen={1};bot.recorder=None
        bot.learn_support(SimpleNamespace(units=lambda *a:[],cities=lambda *a:[city]),6)
        self.assertEqual(bot.unit_cap(city),3)

    def test_production_overlay_cannot_mark_hidden_units_dead(self):
        bot=Bot.__new__(Bot);bot.state=Mock();bot.snap_time=10
        frame=SimpleNamespace(is_city_screen=lambda:False,city_roster_title=Mock())
        city=dict(id=2,name='Athens',x=8,y=35)
        self.assertFalse(bot.confirm_production_city_units(frame,city))
        bot.state.confirm_city_units.assert_not_called();frame.city_roster_title.assert_not_called()
        self.assertEqual(bot.snap_time,10)

    def test_only_matching_city_roster_can_confirm_units(self):
        bot=Bot.__new__(Bot);bot.state=Mock();bot.snap_time=10
        city=dict(id=2,name='Athens',x=8,y=35)
        for title in (None,'Sparta'):
            self.assertFalse(bot.confirm_production_city_units(SimpleNamespace(is_city_screen=lambda:True,city_roster_title=lambda:title),city))
        bot.state.confirm_city_units.assert_not_called()
        self.assertTrue(bot.confirm_production_city_units(SimpleNamespace(is_city_screen=lambda:True,city_roster_title=lambda:'ATHENS'),city))
        bot.state.confirm_city_units.assert_called_once_with(8,35)
        self.assertEqual(bot.snap_time,0)

if __name__=='__main__':unittest.main()
