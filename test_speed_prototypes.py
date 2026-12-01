import unittest
from types import SimpleNamespace
from unittest.mock import Mock
from PIL import Image
from speed_prototypes import PanelCache,EndTurnCache,MenuRowsCache,InspectionBudget,staged_plan,CacheMismatch,cached_menu_rows


class SpeedPrototypeTests(unittest.TestCase):
    def frame(self):return SimpleNamespace(img=Image.new('RGB',(320,200),'black'))

    def test_panel_cache_detects_pixel_and_dictionary_changes(self):
        c=PanelCache();f=self.frame();glyphs={'a':'A'};read=Mock(return_value=['Roman','Catapult'])
        c.read(f,read,glyphs);value=c.read(f,read,glyphs);value.append('corrupt')
        self.assertEqual(c.read(f,read,glyphs),['Roman','Catapult'])
        glyphs['a']='B';c.read(f,read,glyphs)
        f.img.putpixel((3,100),(1,2,3));c.read(f,read,glyphs)
        self.assertEqual(read.call_count,3)

    def test_unknowns_keep_the_original_learning_path(self):
        c=PanelCache();read=Mock(return_value=['?']);f=self.frame()
        c.read(f,read,{});c.read(f,read,{})
        self.assertEqual(read.call_count,2);self.assertEqual(c.hits,0)

    def test_end_turn_boolean_cache_invalidates_on_text_pixels_and_dictionary(self):
        c=EndTurnCache();f=self.frame();glyphs={'x':'A'};read=Mock(return_value=False)
        self.assertFalse(c.read(f,read,glyphs));self.assertFalse(c.read(f,read,glyphs))
        read.return_value=True;f.img.putpixel((4,121),(2,3,4))
        self.assertTrue(c.read(f,read,glyphs))
        glyphs['x']='B';c.read(f,read,glyphs)
        self.assertEqual(read.call_count,3)

    def test_end_turn_cache_agrees_on_saved_scenes_without_learning(self):
        import civbot,ocr
        from test_menus import screen
        glyphs=dict(ocr._glyphs);unknown=dict(ocr._unknown);cache=EndTurnCache()
        for name in ('failure_end_turn','failure_id_worker','government','failure_phalanx_confirm'):
            frame=screen(name);expected=frame.end_of_turn()
            self.assertEqual(cache.read(frame,civbot.Frame.end_of_turn,ocr._glyphs),expected)
            self.assertEqual(cache.read(frame,civbot.Frame.end_of_turn,ocr._glyphs),expected)
        self.assertEqual(ocr._glyphs,glyphs);self.assertEqual(ocr._unknown,unknown)

    def test_menu_cache_matches_scenes_and_returns_independent_char_lists(self):
        import menus,ocr
        from test_menus import screen
        c=MenuRowsCache();before=(dict(ocr._glyphs),dict(ocr._unknown))
        for name in ('government','production','failure_end_turn','failure_id_worker'):
            f=screen(name);expected=menus.rows(f)
            self.assertEqual(c.read(f,menus.rows,ocr._glyphs),expected)
            result=c.read(f,menus.rows,ocr._glyphs)
            if result:result[0][1].append(('BAD',None))
            self.assertEqual(c.read(f,menus.rows,ocr._glyphs),expected)
        self.assertEqual((ocr._glyphs,ocr._unknown),before)

    def test_menu_scan_parameters_and_glyph_changes_invalidate(self):
        c=MenuRowsCache();f=self.frame();glyphs={};read=Mock(return_value=[])
        c.read(f,read,glyphs);c.read(f,read,glyphs)
        c.read(f,read,glyphs,x0=2);c.read(f,read,glyphs,ink=(1,2,3))
        glyphs['a']='X';c.read(f,read,glyphs)
        f.img.putpixel((100,100),(1,2,3));c.read(f,read,glyphs)
        self.assertEqual(read.call_count,5)

    def test_menu_cache_verifies_hits_and_detects_a_deliberately_corrupted_entry(self):
        c=MenuRowsCache(verify=True);f=self.frame();read=Mock(return_value=[(8,[('A','key')],'A')])
        c.read(f,read,{});c.read(f,read,{})
        self.assertEqual(c.checks,1)
        key=next(iter(c.data));c.data[key]=[(8,[('B','bad')],'B')]
        with self.assertRaises(CacheMismatch):c.read(f,read,{})
        self.assertEqual(c.mismatches,1)

    def test_menu_cache_delegates_unsupported_shapes_and_parameters(self):
        c=MenuRowsCache();original=Mock(return_value=[]);f=self.frame()
        c.read(SimpleNamespace(px=None),original,{})
        c.read(f,original,{},ink=[0,0,0])
        c.read(f,original,{},x0=2.0)
        self.assertEqual(c.delegated,3);self.assertFalse(c.data)
        with self.assertRaises(ValueError):MenuRowsCache(0)

    def test_menu_cache_accounts_for_scanner_implementation_changes(self):
        import ocr
        from unittest.mock import patch
        c=MenuRowsCache();original=Mock(return_value=[]);f=self.frame()
        c.read(f,original,{})
        with patch('ocr.read_chars',Mock()):c.read(f,original,{})
        self.assertEqual(c.misses,2)

    def test_menu_cache_context_restores_original_after_failure(self):
        import menus
        original=menus.rows
        with self.assertRaises(RuntimeError):
            with cached_menu_rows(verify=True):raise RuntimeError('fixture')
        self.assertIs(menus.rows,original)

    def test_inspection_emergencies_bypass_budget_and_old_work_is_not_starved(self):
        q=InspectionBudget(1,2)
        for i in range(5):q.add(i,0,urgent=i==4)
        self.assertEqual({c for c,_,_ in q.take(0)},{0,4})
        q.take(1)
        self.assertEqual({c for c,_,_ in q.take(2)},{2,3})
        self.assertFalse(q.pending)

    def test_duplicate_inspections_coalesce_without_losing_urgency(self):
        q=InspectionBudget();q.add('Rome',1);q.add('Rome',2,True)
        self.assertEqual(q.take(2),[('Rome',1,True)])

    def test_final_budget_cannot_reuse_screening_positions(self):
        with self.assertRaises(ValueError):staged_plan(['a'],['1'],['2'],['1'])
        self.assertTrue(staged_plan(['a'],['1'],['2'],['3'])['stages'][-1]['retain_censored'])


if __name__=='__main__':unittest.main()
