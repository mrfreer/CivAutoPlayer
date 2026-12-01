import unittest
import json
import hashlib
from pathlib import Path
from unittest.mock import Mock,patch
from PIL import Image
import quiz
from civbot import Bot,BotStop,Frame,GameTurnChanged

class LiveQuizTests(unittest.TestCase):
    def test_all_manual_quiz_answers_match_local_table(self):
        audit=json.loads((Path(__file__).parent/'tests/fixtures/quiz-manual-audit.json').read_text())
        local=quiz.library()[0]
        self.assertEqual(len(audit['quiz_answers']),54)
        self.assertEqual(set(audit['quiz_answers']),{k for k,v in local.items() if len(v)==2})
        for name,expected in audit['quiz_answers'].items():
            self.assertEqual(set(local[name]),set(expected),name)

    def physics(self):
        return Frame(Image.open(Path(__file__).parent/'tests/fixtures/quiz-physics-live.png')
                     .convert('RGB').resize((320,200),Image.Resampling.NEAREST))

    def test_physics_reads_all_eleven_rows_including_bottom_answers(self):
        options=quiz.read_options(self.physics())
        self.assertEqual(len(options),11)
        self.assertEqual(options[-2:],[('Physics and Invention',166),('Mathematics and Philosophy',174)])
        self.assertEqual(quiz.answer(self.physics().img,[n for n,y in options])[:2],
                         ('Mathematics and Navigation','Physics'))

    def simulator(self,drop_arrows=False,drop_enter=False,fixture='physics',answer_index=8):
        # The captured question supplies real OCR, artwork, row pitch, and ink.
        # Only keyboard delivery and the game's highlight/exit are simulated.
        first=Frame(Image.open(Path(__file__).parent/f'tests/fixtures/quiz-{fixture}-live.png')
                    .convert('RGB').resize((320,200),Image.Resampling.NEAREST))
        base=first.img.copy(); px=base.load()
        for y in range(90,184):
            for x in range(104,310):
                r,g,b=px[x,y]
                if r<120 and g>200 and b>200:px[x,y]=quiz.BG
        state={'index':0,'closed':False,'keys':[]}
        def grab():
            if state['closed']:return Frame(Image.new('RGB',(320,200),quiz.BG))
            img=base.copy(); px=img.load(); top=93+state['index']*8
            for y in range(top,top+8):
                for x in range(104,310):
                    if px[x,y]==quiz.BG:px[x,y]=(12,227,235)
            return Frame(img)
        def press(key):
            state['keys'].append(key)
            if key=='enter':
                self.assertEqual(state['index'],answer_index,'Never submit the wrong highlighted row')
                if not drop_enter:state['closed']=True
            elif not drop_arrows:
                state['index']+=(1 if key=='down' else -1)
        bot=Bot.__new__(Bot);bot.snapshot=Mock();bot.recorder=Mock()
        bot.grab=grab;bot.press=press
        return bot,state

    @patch('civbot.time.sleep')
    def test_complete_physics_interaction_verifies_highlight_and_screen_exit(self,sleep):
        bot,state=self.simulator()
        self.assertTrue(bot.handle_quiz(bot.grab()))
        self.assertEqual(state['keys'],['down']*8+['enter'])
        self.assertTrue(state['closed']);self.assertIsNone(bot.quiz_pending)
        self.assertIn('quiz_screen_closed',[c.args[0] for c in bot.recorder.event.call_args_list])

    @patch('civbot.time.sleep')
    def test_turn_guard_interruption_retries_correct_answer(self,sleep):
        bot,state=self.simulator(); press=bot.press
        bot.press=Mock(side_effect=GameTurnChanged)
        with self.assertRaises(GameTurnChanged):bot.handle_quiz(bot.grab())
        bot.press=press
        bot.handle_quiz(bot.grab())
        self.assertTrue(state['closed'])

    @patch('civbot.time.sleep')
    def test_dropped_arrow_never_submits_and_retries_are_bounded(self,sleep):
        bot,state=self.simulator(drop_arrows=True)
        for _ in range(3):bot.handle_quiz(bot.grab())
        with self.assertRaisesRegex(BotStop,'quiz_input_unverified'):bot.handle_quiz(bot.grab())
        self.assertNotIn('enter',state['keys'])

    @patch('civbot.time.sleep')
    def test_dropped_enter_retries_same_correct_answer_without_false_success(self,sleep):
        bot,state=self.simulator(drop_enter=True)
        bot.handle_quiz(bot.grab());bot.handle_quiz(bot.grab())
        self.assertEqual(state['keys'],['down']*8+['enter','enter'])
        self.assertNotIn('quiz_screen_closed',[c.args[0] for c in bot.recorder.event.call_args_list])

    def test_missing_correct_option_does_not_promote_another_picture(self):
        self.assertEqual(quiz.answer(self.physics().img,['Mathematics and Philosophy'])[:2],
                         (None,'Physics'))

    @patch('civbot.time.sleep')
    def test_actual_success_and_failure_pages_verify_game_verdict(self,sleep):
        from test_menus import screen
        for fixture,expected in [('quiz_success','correct'),('quiz_failure','incorrect')]:
            bot,state=self.simulator();grab=bot.grab
            bot.grab=lambda: screen(fixture) if state['closed'] else grab()
            if expected=='incorrect':
                with self.assertRaisesRegex(BotStop,'quiz_incorrect_answer'):bot.handle_quiz(bot.grab())
            else:
                bot.handle_quiz(bot.grab())
            result=[c.kwargs for c in bot.recorder.event.call_args_list if c.args[0]=='quiz_result_verified']
            self.assertEqual(result[0]['result'],expected)
            bot.press=Mock()
            self.assertFalse(bot.handle_quiz(screen(fixture)))
            bot.press.assert_not_called()

    def test_failed_live_questions_now_match_correct_picture_and_answer(self):
        options=['Mysticism and Mathematics','Trade and The Republic','University and Medicine',
                 'Philosophy and Industrialization','Philosophy and Literacy','Metallurgy and Magnetism',
                 'Combustion and Physics','Medicine and The Corporation','Philosophy and Trade',
                 'Mathematics and Philosophy','Writing and Code of Laws']
        for name,expected in [('Medicine','Philosophy and Trade'),('Literacy','Writing and Code of Laws')]:
            image=Image.open(Path(__file__).parent/f'tests/fixtures/quiz-{name.lower()}-live.png').convert('RGB')
            image=image.resize((320,200),Image.Resampling.NEAREST)
            answer,tech,score=quiz.answer(image,options)
            self.assertEqual((answer,tech),(expected,name));self.assertGreater(score,.99)

    def test_clean_reference_self_matches_remain_exact(self):
        for name,picture in quiz.library()[1].items():
            self.assertAlmostEqual(quiz.similarity(picture,picture),1.0,msg=name)

    def test_manual_audited_electricity_and_superconductor_labels_cannot_swap(self):
        audit=json.loads((Path(__file__).parent/'tests/fixtures/quiz-picture-audit.json').read_text())
        for name,digest in audit['corrected_references'].items():
            path=Path(quiz.PIC_DIR)/(name+'.png')
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),digest,name)

    def test_exact_failed_electricity_screen_selects_third_answer(self):
        bot,state=self.simulator(fixture='electricity',answer_index=2)
        frame=bot.grab();options=quiz.read_options(frame)
        self.assertEqual(len(options),6)
        self.assertEqual(options[2][0],'Metallurgy and Magnetism')
        answer,tech,score=quiz.answer(frame.img,[n for n,y in options])
        self.assertEqual((answer,tech),('Metallurgy and Magnetism','Electricity'))
        self.assertGreater(score,.9)
        self.assertEqual(quiz.answer(frame.img,['Plastics and Mass Production'])[:2],(None,'Electricity'))

    @patch('civbot.time.sleep')
    def test_failed_electricity_question_full_interaction_and_explicit_verdict(self,sleep):
        from test_menus import screen
        bot,state=self.simulator(fixture='electricity',answer_index=2);grab=bot.grab
        bot.grab=lambda:screen('quiz_success') if state['closed'] else grab()
        self.assertTrue(bot.handle_quiz(bot.grab()))
        self.assertEqual(state['keys'],['down','down','enter'])
        result=[c.kwargs for c in bot.recorder.event.call_args_list if c.args[0]=='quiz_result_verified']
        self.assertEqual(result[0]['technology'],'Electricity')
        self.assertEqual(result[0]['result'],'correct')

    def test_superconductor_artwork_keeps_its_own_answer(self):
        # Independently audited reverse side of the mislabeled pair.
        picture=Image.open(Path(quiz.PIC_DIR)/'Superconductor.png').convert('RGB')
        frame=Image.new('RGB',(320,200),quiz.BG);frame.paste(picture,(10,90))
        answer,tech,score=quiz.answer(frame,['Metallurgy and Magnetism','Plastics and Mass Production'])
        self.assertEqual((answer,tech),('Plastics and Mass Production','Superconductor'))
        self.assertGreater(score,.9)

    def test_uncertain_picture_never_clicks_first_option(self):
        bot=Bot.__new__(Bot);bot.screen_says=Mock(return_value=True)
        bot.snapshot=Mock();bot.press=Mock();bot.recorder=Mock()
        rows=[(60,[],'Philosophy and Trade'),(70,[],'Writing and Code of Laws'),(80,[],'Mysticism and Mathematics')]
        frame=Mock()
        assessment=dict(answer=None,technology='Medicine',picture_score=.58,accepted=False,
                        reason='picture_too_weak',page_range=None)
        with patch('civbot.menus.rows',return_value=rows),patch('civbot.quiz.assess',return_value=assessment):
            with self.assertRaisesRegex(BotStop,'quiz_answer_unverified'):bot.handle_quiz(frame)
        bot.press.assert_not_called()

    def test_page_ranges_read_from_all_captured_questions(self):
        for name,expected in [('physics',(81,90)),('electricity',(31,40)),
                              ('steam-engine',(111,120)),('medicine',(71,80)),('literacy',(61,70))]:
            img=Image.open(Path(__file__).parent/f'tests/fixtures/quiz-{name}-live.png').convert('RGB')
            img=img.resize((320,200),Image.Resampling.NEAREST)
            self.assertEqual(quiz.read_page_range(img),expected,name)

    @patch('civbot.time.sleep')
    def test_steam_engine_three_clues_and_verified_keyboard_interaction(self,sleep):
        from test_menus import screen
        bot,state=self.simulator(fixture='steam-engine',answer_index=7);grab=bot.grab
        first=grab();assessment=quiz.assess(first.img,[n for n,y in quiz.read_options(first)])
        self.assertTrue(assessment['accepted'])
        self.assertEqual(assessment['reason'],'picture_page_and_answer_agree')
        self.assertEqual(assessment['manual_page'],115)
        self.assertEqual(assessment['page_range'],(111,120))
        self.assertLess(assessment['picture_score'],.6)
        self.assertEqual(assessment['answer'],'Physics and Invention')
        bot.grab=lambda:screen('quiz_success') if state['closed'] else grab()
        bot.handle_quiz(first)
        self.assertEqual(state['keys'],['down']*7+['enter'])
        events=[c for c in bot.recorder.event.call_args_list if c.args[0]=='quiz_assessment']
        self.assertEqual(events[0].kwargs['manual_page'],115)
        results=[c.kwargs for c in bot.recorder.event.call_args_list if c.args[0]=='quiz_result_verified']
        self.assertEqual(results[0]['result'],'correct')

    def test_steam_engine_without_readable_page_hint_remains_unverified(self):
        bot,_=self.simulator(fixture='steam-engine',answer_index=7)
        frame=bot.grab();frame.img.paste(quiz.BG,(0,180,150,198))
        names=[n for n,y in quiz.read_options(frame)]
        assessment=quiz.assess(frame.img,names)
        self.assertFalse(assessment['accepted'])
        self.assertEqual(assessment['reason'],'picture_too_weak')

    def test_conflicting_pages_stop_even_a_perfect_picture(self):
        bot,state=self.simulator()
        with patch('quiz.read_page_range',return_value=(111,120)):
            with self.assertRaisesRegex(BotStop,'quiz_answer_unverified'):
                bot.handle_quiz(bot.grab())
        self.assertEqual(state['keys'],[])

    def test_page_hint_cannot_rescue_weak_or_ambiguous_artwork(self):
        bot,_=self.simulator(fixture='steam-engine',answer_index=7)
        frame=bot.grab();names=[n for n,y in quiz.read_options(frame)]
        reqs,pics=quiz.library()
        tiny=({'Steam Engine':reqs['Steam Engine'],'Superconductor':reqs['Superconductor']},
              {'Steam Engine':pics['Steam Engine'],'Superconductor':pics['Superconductor']})
        for scores,reason in [([.49,.2],'picture_too_weak'),([.59,.55],'picture_ambiguous')]:
            with patch('quiz.library',return_value=tiny),patch('quiz.similarity',side_effect=scores):
                assessment=quiz.assess(frame.img,names)
            self.assertFalse(assessment['accepted'])
            self.assertEqual(assessment['reason'],reason)

    def test_missing_or_duplicate_correct_option_is_not_guessed(self):
        bot,_=self.simulator(fixture='steam-engine',answer_index=7);frame=bot.grab()
        for names in [['Plastics and Mass Production'],['Physics and Invention']*2]:
            assessment=quiz.assess(frame.img,names)
            self.assertFalse(assessment['accepted'])
            self.assertEqual(assessment['technology'],'Steam Engine')
            self.assertEqual(assessment['reason'],'answer_missing_or_ambiguous')

    def test_page_reader_never_substitutes_unknown_digits_or_separators(self):
        img=Image.new('RGB',(320,200),quiz.BG)
        for text in ['Pages 11?-120','Pages 111?120','Pages 120-111',
                     'Pages 111-130','Pages 11-120','Pages 0-9']:
            rows=[(184,[(c,None) for c in text],text)]
            with patch('menus.rows',return_value=rows):
                self.assertIsNone(quiz.read_page_range(img),text)

    def test_manual_page_table_covers_reference_library(self):
        self.assertEqual(set(quiz.PAGES),set(quiz.library()[0]))

if __name__=='__main__':unittest.main()
