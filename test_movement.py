import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
import movement
import navigation
from civbot import Bot, UnitInfo


class MovementTests(unittest.TestCase):
    def test_failure_is_directed_per_unit_and_expires(self):
        g = movement.RejectedMoves()
        g.reject(7, (79, 4), (1, 0), 10)
        self.assertTrue(g.blocked(7, (79, 4), (1, 0), 10))
        self.assertFalse(g.blocked(8, (79, 4), (1, 0), 10))
        self.assertFalse(g.blocked(7, (0, 4), (-1, 0), 10))
        self.assertTrue(g.blocked(7, (79, 4), (1, 0), 12))
        self.assertFalse(g.blocked(7, (79, 4), (1, 0), 18))

    def test_repeated_rejection_extends_cooldown_but_success_clears_it(self):
        g=movement.RejectedMoves()
        g.reject(7,(58,19),(0,1),1)
        self.assertFalse(g.blocked(7,(58,19),(0,1),9))
        g.reject(7,(58,19),(0,1),9)
        self.assertTrue(g.blocked(7,(58,19),(0,1),24))
        self.assertFalse(g.blocked(7,(58,19),(0,1),25))
        g.reject(7,(58,19),(0,1),25)
        g.succeeded(7,(58,19),(0,1))
        self.assertFalse(g.blocked(7,(58,19),(0,1),26))

    def test_failure_recorded_for_actual_exploration_order(self):
        import exploration
        b,info=self.make_bot()
        b.exploration_map=exploration.Map()
        b.exploration_map.orders[7]=((4,5),(1,0),1,(58,20))
        b.recorder=Mock()
        b.movement_state=Mock(return_value=(4,5,1,1,'Phalanx'))
        with patch('civbot.time.sleep'),patch('civbot.time.monotonic',side_effect=[0,0,2]):
            b.act(info,['kp6','space'])
        self.assertEqual(b.exploration_map.route_failures[(58,20)],[1])
        self.assertIn('exploration_route_rejected',[c.args[0] for c in b.recorder.event.call_args_list])

    def test_route_can_reach_same_tile_by_a_different_edge(self):
        world = SimpleNamespace(is_land=lambda x, y: (x, y) in {(1, 1), (2, 1), (1, 2)})
        self.assertEqual(navigation.next_step(world, (1, 1), (2, 1),
                         blocked_edges={((1, 1), (2, 1))}), (0, 1))

    def make_bot(self):
        b = Bot.__new__(Bot)
        info = UnitInfo(['Romans', 'Phalanx', 'Moves: 1', 'Rome', '(Plains)'])
        frame = Mock()
        frame.is_map_view.return_value = True
        frame.has_popup.return_value = False
        frame.panel_lines.return_value = info.lines
        b.grab = Mock(return_value=frame)
        b.press = Mock()
        b.wait_change = Mock(return_value=True)  # animation would previously claim success
        b.moving_unit_id = 7
        b.rejected_moves = movement.RejectedMoves()
        b.turns_seen = {1}
        b.verbose = False
        return b, info

    def test_no_movement_is_remembered_and_not_repeated(self):
        b, info = self.make_bot()
        b.movement_state = Mock(return_value=(4, 5, 1, 1, 'Phalanx'))
        with patch('civbot.time.sleep'), patch('civbot.time.monotonic', side_effect=[0, 0, 2]):
            self.assertTrue(b.act(info, ['kp6', 'space']))
        self.assertEqual([c.args[0] for c in b.press.call_args_list], ['kp6', 'space'])
        b.press.reset_mock()
        self.assertTrue(b.act(info, ['kp6', 'space']))
        b.press.assert_called_once_with('space')

    def test_spent_movement_points_count_as_progress_even_without_displacement(self):
        b, info = self.make_bot()
        b.movement_state = Mock(side_effect=[(4, 5, 1, 1, 'Phalanx'), (4, 5, 0, 1, 'Phalanx')])
        with patch('civbot.time.sleep'), patch('civbot.time.monotonic', return_value=0):
            self.assertTrue(b.act(info, ['kp6', 'space']))
        b.press.assert_called_once_with('kp6')
        self.assertEqual(b.rejected_moves.edges(7, 1), set())

    def test_popup_is_handled_before_any_move(self):
        b, info = self.make_bot()
        b.grab.return_value.has_popup.return_value = True
        b.movement_state = Mock(return_value=(4, 5, 1, 1, 'Phalanx'))
        with patch('civbot.time.sleep'), patch('civbot.time.monotonic', return_value=0):
            self.assertTrue(b.act(info, ['kp6', 'kp9']))
        b.press.assert_not_called()

    def test_popup_after_first_move_prevents_a_second_move(self):
        b,info=self.make_bot();frame=b.grab.return_value
        popup=Mock();popup.is_map_view.return_value=True;popup.has_popup.return_value=True
        b.grab.side_effect=[frame,frame,popup]
        b.movement_state=Mock(return_value=(4,5,1,1,'Phalanx'))
        with patch('civbot.time.sleep'),patch('civbot.time.monotonic',return_value=0):
            self.assertTrue(b.act(info,['kp6','kp9']))
        b.press.assert_called_once_with('kp6')


if __name__ == '__main__':
    unittest.main()
