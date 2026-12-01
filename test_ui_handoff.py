import unittest
from types import SimpleNamespace
from unittest.mock import Mock,patch
from civbot import Bot,BotStop
import confirmation_guard as cg,diplomacy
from test_menus import screen
import test_selection_stall as selection_tests
import test_projects as project_tests

class UIHandoffTests(unittest.TestCase):
    def test_production_scene_discards_previous_acquisition_time_without_fake_recovery(self):
        b=Bot.__new__(Bot);b.grab=Mock(return_value=screen('failure_phalanx_confirm'))
        b.handle_city_name=Mock(return_value=False);b.reset_acknowledgement_on_map=Mock()
        b.handle_popup=Mock();b.diplo_before=None;b.turns_seen={1};b.recorder=Mock()
        b.identity_acquisition_since=-100;b.identity_wait_sent=True;b.identity_wait_attempted=True
        b.step()
        self.assertFalse(hasattr(b,'identity_acquisition_since'))
        self.assertFalse(hasattr(b,'identity_wait_sent'))
        b.handle_popup.assert_called_once();b.recorder.event.assert_not_called()

    def test_late_wait_has_fifteen_seconds_to_complete(self):
        b,i,s=selection_tests.SelectionStallTests().bot();b.identity_acquisition_since=0
        with patch('civbot.time.monotonic',return_value=30):self.assertTrue(b.selection_retry('no_anchor_match',i,s,1))
        with patch('civbot.time.monotonic',return_value=31):self.assertFalse(b.selection_retry('selection_changed',i,s,1))
        with patch('civbot.time.monotonic',return_value=45):
            with self.assertRaises(BotStop):b.selection_retry('selection_changed',i,s,1)
        b.press.assert_called_once_with('w')

    def test_verified_departure_renews_only_its_own_dialog_budget(self):
        g=cg.Guard();find=['find_city','Rome'];other=['production','Rome']
        for _ in range(2):self.assertTrue(g.allow(find,'same'));self.assertTrue(g.allow(other,'same'))
        self.assertFalse(g.allow(find,'same'));g.confirmed(find)
        self.assertTrue(g.allow(find,'same'));self.assertFalse(g.allow(other,'same'))

    def test_actual_treaty_offer_refused_during_empty_aggressive_assembly(self):
        f=screen('peace_offer_worthy');rows=diplomacy.options(f)
        b=Bot.__new__(Bot);b.bot_profile='army-aggressive';b.campaign=SimpleNamespace(phase='assembly',members={})
        self.assertEqual(b.diplomacy_choice(f,rows)[0],0)
        f.img.paste('purple',(0,0,320,130))
        self.assertEqual(b.diplomacy_choice(f,rows)[0],0)
        b.bot_profile='builder';self.assertEqual(b.diplomacy_choice(f,rows)[0],1)
        b.bot_profile='army-aggressive';b.campaign.phase='idle';self.assertEqual(b.diplomacy_choice(f,rows)[0],1)

    def test_verified_negative_replies_decline_trade_extortion_and_third_party_war(self):
        b=Bot.__new__(Bot);b.bot_profile='army-aggressive';b.campaign=SimpleNamespace(phase='assembly',members={})
        for name in ('never','no_babylon','no_china','no_germany','ignore_threat','ignore_america','laugh_babylon','ignore_china','ignore_germany','never_mongol'):
            f=screen('campaign_refusal_'+name);rows=diplomacy.options(f)
            self.assertEqual(b.diplomacy_choice(f,rows)[0],0,name)
        for name in ('worthy','babylon','china','egypt'):
            f=screen('peace_offer_'+name)
            self.assertTrue(diplomacy.verified_peace_offer(f,diplomacy.options(f)),name)

    def test_actual_controller_confirms_refusal_on_recorded_offer(self):
        f=screen('peace_offer_worthy');closed=[False]
        b=Bot.__new__(Bot);b.bot_profile='army-aggressive';b.campaign=SimpleNamespace(phase='assembly',members={})
        b.diplo_before=object();b.diplo_answers=[];b.diplo_shots=[];b.diplomacy_guard=diplomacy.ProgressGuard()
        b.snapshot=Mock(return_value='refusal.png')
        b.press=Mock(side_effect=lambda key:closed.__setitem__(0,True) if key=='enter' else None)
        b.grab=Mock(side_effect=lambda:screen('enter_guard_ocean_map') if closed[0] else f)
        with patch('civbot.time.sleep'):self.assertTrue(b.handle_diplomacy(f))
        b.press.assert_called_once_with('enter')
        self.assertIn('verified peace',b.diplo_answers[0])

    def test_treaty_keywords_and_both_choices_are_required(self):
        for box in [(211,143,237,151),(49,167,96,175),(49,175,96,183)]:
            f=screen('peace_offer_worthy');rows=diplomacy.options(f);f.img.paste((220,220,160),box)
            self.assertFalse(diplomacy.verified_peace_offer(f,rows))
        f=screen('tribute');self.assertFalse(diplomacy.verified_peace_offer(f,diplomacy.options(f)))

    def test_committed_unit_overlay_gets_one_verified_escape(self):
        b,c,s=project_tests.ProjectTests().setup_bot();c.update(production=2,shields=12)
        s.unit_type=lambda k:dict(name='Phalanx');b.state=None;b.force_defender={'Rome'}
        b.planner=SimpleNamespace(chosen={});b.managed={};b.last_year='1000 BC';b.production_guard=diplomacy.ProgressGuard()
        closed=[False]
        b.press=Mock(side_effect=lambda key:closed.__setitem__(0,True) if key=='esc' else None)
        b.wait_change=Mock();b.select_item=Mock(return_value=True)
        frame=SimpleNamespace(is_city_screen=lambda:False,is_map_view=lambda:True,has_popup=lambda:False)
        b.grab=Mock(return_value=frame);b.my_civ=lambda state:1
        menu=('Rome',[('Phalanx',10,100)])
        with patch('civbot.production.read_menu',side_effect=lambda _f:None if closed[0] else menu),patch('civbot.production.highlighted_item',return_value=0),patch('civbot.time.sleep'):
            self.assertTrue(b.choose_production(frame))
        b.press.assert_called_once_with('esc');self.assertEqual(c['shields'],12)

if __name__=='__main__':unittest.main()
