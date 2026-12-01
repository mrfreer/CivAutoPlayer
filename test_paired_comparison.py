import json
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
import paired_comparison as paired

class PairedComparisonTests(unittest.TestCase):
    def test_load_menu_requires_all_labels_and_one_verified_highlight(self):
        from test_menus import screen
        frame=screen('saved_load_menu')
        self.assertEqual(paired.load_menu_selection(frame),0)
        # Move only the selection fill while preserving the text.
        selected=frame.px[105,145];plain=frame.px[105,153]
        for y in range(142,159):
            for x in range(103,219):
                if y<151 and frame.px[x,y]==selected:frame.px[x,y]=plain
                elif 151<=y<159 and frame.px[x,y]==plain:frame.px[x,y]=selected
        self.assertEqual(paired.load_menu_selection(frame),1)
        for name in ('saved_loader_title','saved_load_slot_zero','failure_powergraph'):
            self.assertIsNone(paired.load_menu_selection(screen(name)))

    def test_road_trial_changes_only_road_policy(self):
        plan=paired.prepare(self.root/'roads',[self.save('a',1)],100,variant_b='early_city_roads',repeats=3)
        self.assertEqual(plan['rule'],'early_city_roads')
        for repeat in range(1,4):
            jobs=[j for j in plan['jobs'] if j['repeat']==repeat]
            self.assertEqual({j['profile'] for j in jobs},{'balanced'})
            self.assertEqual({j['city_roads'] for j in jobs},{'off','early'})
            self.assertEqual(jobs[0]['seed'],jobs[1]['seed'])

    def test_saved_loader_title_is_recognized_but_unrelated_screens_are_not(self):
        from test_menus import screen
        from civbot import Frame
        from PIL import Image
        self.assertTrue(paired.saved_title_screen(screen('saved_loader_title')))
        for name in ['saved_load_slot_zero','failure_powergraph','failure_production_overlay']:
            self.assertFalse(paired.saved_title_screen(screen(name)))
        self.assertFalse(paired.saved_title_screen(Frame(Image.new('RGB',(320,200)))))
    def test_rule_trial_repeats_are_paired_and_counterbalanced(self):
        out=self.root/'trial'
        plan=paired.prepare(out,[self.save('a',1)],300,variant_b='safe_second_city',repeats=3)
        self.assertEqual(plan['kind'],'ab_rule')
        self.assertEqual(len(plan['jobs']),6)
        self.assertEqual([j['replica'] for j in plan['jobs']],list('ABBAAB'))
        for repeat in range(1,4):
            jobs=[j for j in plan['jobs'] if j['repeat']==repeat]
            self.assertEqual(jobs[0]['seed'],jobs[1]['seed'])
            self.assertEqual({j['variant'] for j in jobs},{'control','safe_second_city'})
        self.assertEqual(len(paired.summarize(out,plan)['pairs']),3)
        with self.assertRaises(ValueError):
            paired.prepare(self.root/'bad',[self.save('b',2)],300,'balanced','science','safe_second_city')
    def test_science_profile_comparison_changes_only_the_planned_profile(self):
        out=self.root/'experiment';plan=paired.prepare(out,[self.save('a',1)],10,'balanced','science')
        self.assertEqual(plan['kind'],'ab_profile')
        self.assertEqual([j['profile'] for j in plan['jobs']],['balanced','science'])
        self.assertEqual(plan['jobs'][0]['seed'],plan['jobs'][1]['seed'])
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(dir='build');self.root=Path(self.temp.name)
        self.addCleanup(self.temp.cleanup)
    def save(self,name,byte):
        p=self.root/(name+'.SVE');p.write_bytes(bytes([byte])*37856);p.with_suffix('.MAP').write_bytes(bytes([byte])*100)
        return p
    def test_plan_pairs_hashes_seeds_and_counterbalances_order(self):
        a=self.save('a',1);b=self.save('b',2);out=self.root/'experiment'
        plan=paired.prepare(out,[a,b],10)
        self.assertEqual([j['replica'] for j in plan['jobs']],list('ABBA'))
        self.assertEqual(plan['jobs'][0]['seed'],plan['jobs'][1]['seed'])
        self.assertEqual(paired.digest(out/'starts/start-01/CIVIL0.SVE'),paired.digest(a))
        a.write_bytes(b'x'*37856)
        self.assertNotEqual(paired.digest(out/'starts/start-01/CIVIL0.SVE'),paired.digest(a))
    def test_rejects_duplicates_missing_maps_and_existing_output(self):
        p=self.save('a',1)
        with self.assertRaises(ValueError):paired.prepare(self.root/'bad',[p,p])
        self.assertFalse((self.root/'bad').exists())
        p.with_suffix('.MAP').unlink()
        with self.assertRaises(ValueError):paired.prepare(self.root/'bad',[p])
        with self.assertRaises(ValueError):paired.prepare(self.root,[])
    def test_context_rejects_changed_save_or_binary(self):
        p=self.save('CIVIL0',1);bot=self.root/'bot.exe';bot.write_bytes(b'bot')
        c=dict(slot=0,game_dir=str(self.root),save_sha256=paired.digest(p),map_sha256=paired.digest(p.with_suffix('.MAP')),bot_sha256=paired.digest(bot))
        paired.validate_context(c,bot)
        bot.write_bytes(b'changed')
        with self.assertRaises(ValueError):paired.validate_context(c,bot)
    def test_pair_report_requires_initial_evidence_and_separates_failures(self):
        out=self.root/'experiment';plan=paired.prepare(out,[self.save('a',1)])
        for job in plan['jobs']:
            folder=out/'jobs'/job['job_id']
            paired.write(folder/'result.json',dict(outcome='horizon',completed_turns=10,summary=dict(initial={},final={})))
        self.assertFalse(paired.summarize(out,plan)['all_starts_matched'])
        for job in plan['jobs']:
            events=out/'jobs'/job['job_id']/'attempt/episodes/run/events.jsonl';events.parent.mkdir(parents=True)
            events.write_text(json.dumps(dict(type='comparison_start_verified',state_sha256='same'))+'\n')
        self.assertTrue(paired.summarize(out,plan)['pairs'][0]['comparable'])
        paired.write(out/'jobs'/plan['jobs'][0]['job_id']/'result.json',dict(outcome='horizon',summary=dict(initial=None,final=None)))
        self.assertFalse(paired.summarize(out,plan)['pairs'][0]['comparable'])
        paired.write(out/'jobs'/plan['jobs'][0]['job_id']/'result.json',dict(outcome='technical_failure',summary={}))
        report=paired.summarize(out,plan)
        self.assertTrue(report['all_starts_matched']);self.assertFalse(report['pairs'][0]['comparable'])
    def test_initial_fingerprint_uses_stable_named_fields(self):
        a=SimpleNamespace(field=lambda name:name.encode());b=SimpleNamespace(field=lambda name:name.encode()+b'changed')
        self.assertEqual(paired.initial_fingerprint(a),paired.initial_fingerprint(a))
        self.assertNotEqual(paired.initial_fingerprint(a),paired.initial_fingerprint(b))

    def test_loader_requires_single_occupied_selected_slot(self):
        from test_menus import screen
        from civbot import Frame
        frame=screen('saved_load_slot_zero')
        self.assertTrue(paired.slot_zero_selected(frame))
        self.assertEqual(paired.saved_civilization(frame),'Romans')
        second=Frame(frame.img.copy());second.img.paste(frame.img.crop((52,78,243,86)),(52,86))
        self.assertFalse(paired.slot_zero_selected(second))
        deselected=Frame(frame.img.copy())
        for x in range(50,244):
            for y in range(77,86):
                if deselected.px[x,y]==(219,207,166):deselected.px[x,y]=(255,255,223)
        self.assertFalse(paired.slot_zero_selected(deselected))

    def test_ocr_template_is_frozen_without_learning_between_replicas(self):
        source=self.root/'glyphs.json';source.write_text('{"shape":"A"}')
        frozen=paired.freeze_glyphs(self.root,source)
        before=paired.digest(frozen);source.write_text('{"shape":"B"}')
        self.assertEqual(paired.digest(paired.freeze_glyphs(self.root,source)),before)
