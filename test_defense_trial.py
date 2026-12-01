import unittest
from types import SimpleNamespace
from unittest.mock import Mock,patch
from civbot import Bot
import defense_trial as trial

def candidate(i,d,empty=False):return dict(key=[i,i,5],distance=d,empty_priority=int(not empty),index=i,city=dict(id=i,x=i,y=5,name=str(i)))
def prediction(i,score):return dict(city_key=[i,i,5],available=True,score=score)

class DefensePriorityTests(unittest.TestCase):
    def test_reinforcement_start_requires_multiple_destinations_and_donor(self):
        self.assertFalse(trial.valid_start([{},{}]));self.assertTrue(trial.valid_start([{}]*9))
    def test_control_is_nearest_but_treatment_uses_learned_risk(self):
        choices=[candidate(1,2),candidate(2,5)];scores=[prediction(1,.2),prediction(2,.8)]
        self.assertEqual(trial.choose(choices,scores,False)[0]['key'][0],1)
        selected,e=trial.choose(choices,scores,True);self.assertEqual(selected['key'][0],2);self.assertTrue(e['changed'])
    def test_empty_city_priority_cannot_be_overridden_by_model(self):
        c=[candidate(1,8,empty=True),candidate(2,1)];p=[prediction(1,.01),prediction(2,.99)]
        self.assertEqual(trial.choose(c,p,True)[0]['key'][0],1)
    def test_missing_scores_fall_back_without_inventing_safety(self):
        c=[candidate(1,2),candidate(2,5)]
        selected,e=trial.choose(c,[prediction(2,.99)],True)
        self.assertEqual(selected['key'][0],1);self.assertFalse(e['available']);self.assertFalse(e['changed'])
    def test_ties_preserve_distance_and_original_order(self):
        c=[candidate(2,5),candidate(1,5)];c[0]['index']=0;c[1]['index']=1
        self.assertEqual(trial.choose(c,[prediction(1,.8),prediction(2,.8)],True)[0]['key'][0],2)
    def test_bot_keeps_same_exclusion_distance_and_garrison_eligibility(self):
        b=Bot.__new__(Bot);b.experiment_variant=trial.VARIANT;b.recorder=None
        near,far,full,home=[candidate(i,d)['city'] for i,d in ((1,1),(2,3),(30,30),(4,4))]
        # City 30 is beyond the existing ten-square range; home is excluded.
        b.threats=Mock(return_value=[(near,[],[{}]),(far,[],[{}]),(full,[],[{}]),(home,[],[{}])])
        b.city_need=lambda s,me,c,n:2
        b.defense_advisor=SimpleNamespace(score=lambda o:[prediction(1,.2),prediction(2,.8),prediction(30,1),prediction(4,1)])
        with patch('civbot.experiments.observe_empire',return_value={}):
            self.assertEqual(b.weak_city_target(None,1,(0,5),exclude='4')['id'],2)
            b.experiment_variant='control';self.assertEqual(b.weak_city_target(None,1,(0,5),exclude='4')['id'],1)
        b.threats.return_value=[(near,[],[{},{}])]
        with patch('civbot.experiments.observe_empire',return_value={}):self.assertIsNone(b.weak_city_target(None,1,(0,5)))

if __name__=='__main__':unittest.main()
