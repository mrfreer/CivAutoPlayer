import unittest
from types import SimpleNamespace
from unittest.mock import Mock,patch
from civbot import Bot,BotStop,Frame,GameTurnChanged
from test_menus import screen
import confirmation_guard,diplomacy,winio

class EmissaryProgressTests(unittest.TestCase):
    def bot(self):
        b=Bot.__new__(Bot);b.press=Mock();b.wait_change=Mock(return_value=False);b.snapshot=Mock();b.recorder=None
        b.game_clock=SimpleNamespace(current=208);return b
    def test_new_nation_has_its_own_budget_without_top_level_step(self):
        first=screen('failure_emissary');second=screen('emissary_zulu_false_stall')
        self.assertNotEqual(diplomacy.emissary_signature(first),diplomacy.emissary_signature(second))
        b=self.bot()
        for _ in range(2):self.assertTrue(b.handle_emissary(first))
        for _ in range(2):self.assertTrue(b.handle_emissary(second))
        with self.assertRaisesRegex(BotStop,'emissary_stalled'):b.handle_emissary(second)
        self.assertEqual(b.press.call_count,4)
    def test_same_prompt_new_native_turn_is_a_new_interaction(self):
        b=self.bot();f=screen('emissary_zulu_false_stall')
        for _ in range(2):b.handle_emissary(f)
        b.game_clock.current+=1;self.assertTrue(b.handle_emissary(f))
    def test_unsent_native_turn_or_focus_change_does_not_spend_retry(self):
        for error in (GameTurnChanged(),winio.NotFocused('test')):
            b=self.bot();f=screen('emissary_zulu_false_stall');b.press.side_effect=error
            with self.assertRaises(type(error)):b.handle_emissary(f)
            self.assertEqual(b.emissary_guard.repeats,0)
            b.press.side_effect=None
            for _ in range(2):self.assertTrue(b.handle_emissary(f))
            with self.assertRaises(BotStop):b.handle_emissary(f)
            self.assertEqual(b.press.call_count,3)
    def test_verified_transition_resets_both_retry_guards(self):
        b=self.bot();f=screen('emissary_zulu_false_stall');context=confirmation_guard.context(f)
        self.assertEqual(context[0],'emissary')
        b.enter_guard=confirmation_guard.Guard()
        b.enter_guard.allow(context);b.enter_guard.allow(context)
        b.wait_change.return_value=True
        for _ in range(4):self.assertTrue(b.handle_emissary(f))
        self.assertTrue(b.enter_guard.allow(context));self.assertEqual(b.emissary_guard.repeats,0)
    def test_map_animation_does_not_change_invitation_identity(self):
        f=screen('emissary_zulu_false_stall');animated=Frame(f.img.copy());animated.img.paste('purple',(0,0,80,65))
        self.assertEqual(diplomacy.emissary_signature(f),diplomacy.emissary_signature(animated))
        b=self.bot();b.handle_emissary(f);b.handle_emissary(animated)
        with self.assertRaises(BotStop):b.handle_emissary(f)
    def test_verified_leader_scene_clears_pending_invitation_without_step(self):
        b=self.bot();f=screen('emissary_zulu_false_stall');b.handle_emissary(f)
        context=b.emissary_context;b.enter_guard=confirmation_guard.Guard()
        b.enter_guard.allow(context);b.enter_guard.allow(context)
        b.diplo_before=None;b.snap=Mock(return_value=None);b.diplomacy_guard=diplomacy.ProgressGuard()
        self.assertTrue(b.handle_diplomacy(screen('runtime_diplomacy_158_211_211')))
        self.assertTrue(b.enter_guard.allow(context));self.assertEqual(b.emissary_guard.repeats,0)
    def test_semantic_wait_ignores_animation_and_one_missing_frame(self):
        f=screen('emissary_zulu_false_stall');animated=Frame(f.img.copy());animated.img.paste('purple',(0,0,80,65))
        mapframe=screen('failure_end_turn');b=Bot.__new__(Bot)
        b.grab=Mock(side_effect=[animated,mapframe,f,mapframe,mapframe])
        # Advance simulated time per poll; image recognition speed is irrelevant
        # to whether a transient missing panel resets the stability counter.
        now=[0.0]
        def advance(seconds):now[0]+=seconds
        with patch('civbot.time.sleep',side_effect=advance),patch('civbot.time.time',side_effect=lambda:now[0]):
            self.assertTrue(b.wait_change(f,timeout=10,menu_reader=diplomacy.emissary_signature,stable_samples=2))
        self.assertEqual(b.grab.call_count,5)

if __name__=='__main__':unittest.main()
