import unittest
from unittest.mock import Mock
from types import SimpleNamespace
import donor_safety as ds
from civbot import Bot

def city(i=1,x=10,y=10,owner=1):return dict(id=i,name='City'+str(i),x=x,y=y,owner=owner)
def unit(i,kind='Phalanx',x=10,y=10,civ=1,attack=1,defence=2,fortified=False,**kw):
    return dict(id=i,type=kind,x=x,y=y,civ=civ,attack=attack,defence=defence,fortified=fortified,sentry=False,**kw)
def distance(a,b):return max(min(abs(a[0]-b[0]),80-abs(a[0]-b[0])),abs(a[1]-b[1]))

class DonorSafetyTests(unittest.TestCase):
    def assess(self,extra=(),guards=None,cities=None):
        leaving=unit(1);guards=guards if guards is not None else [unit(2,fortified=True),unit(3,kind='Militia',defence=1,fortified=True)]
        return ds.assess(city(),leaving,[leaving]+guards+list(extra),cities or [city()],1,{0,2},distance)
    def test_nearby_field_strength_can_veto_a_numerically_spare_guard(self):
        e=self.assess([unit(5,'Catapult',x=15,civ=2,attack=6)])
        self.assertTrue(e['veto']);self.assertEqual(e['remaining_defence'],4.5);self.assertEqual(e['nearby_attack'],6)
    def test_quiet_and_sufficiently_defended_donors_pass(self):
        self.assertFalse(self.assess()['veto'])
        self.assertFalse(self.assess([unit(5,'Militia',x=14,civ=2,attack=1)])['veto'])
    def test_peaceful_distant_naval_and_city_garrison_units_do_not_count_as_approach(self):
        for enemy,cities in ((unit(5,'Catapult',x=15,civ=3,attack=6),None),
                             (unit(5,'Catapult',x=17,civ=2,attack=6),None),
                             (unit(5,'Battleship',x=12,civ=2,attack=12),None),
                             (unit(5,'Catapult',x=15,civ=2,attack=6,fortified=True),[city(),city(2,x=15,owner=2)])):
            self.assertFalse(self.assess([enemy],cities=cities)['veto'])
    def test_world_wrap_and_barbarians_are_included(self):
        c=city(x=1);leaving=unit(1,x=1);guard=unit(2,x=1)
        e=ds.assess(c,leaving,[leaving,guard,unit(5,'Legion',x=79,civ=0,attack=3)],[c],1,{0},distance)
        self.assertTrue(e['veto'])
    def test_unverified_outgoing_identity_is_not_assumed_safe(self):
        e=ds.assess(city(),unit(1),[unit(2)],[city()],1,{2},distance)
        self.assertFalse(e['available']);self.assertTrue(e['veto'])
    def test_control_logs_same_advice_but_only_treatment_waits(self):
        b=Bot.__new__(Bot);b.donor_safety_experiment=True;b.turns_seen={1};b.recorder=Mock()
        leaving=unit(1);s=SimpleNamespace(diplomacy=lambda me,c:dict(peace=c!=2),
            units=lambda:[leaving,unit(2),unit(5,'Catapult',x=15,civ=2,attack=6)],cities=lambda:[city()])
        b.experiment_variant='control';self.assertFalse(b.donor_should_wait(s,1,city(),leaving,city(2,x=12)))
        b.experiment_variant=ds.VARIANT;self.assertTrue(b.donor_should_wait(s,1,city(),leaving,city(2,x=12)))
        self.assertEqual(b.recorder.event.call_args.kwargs['destination'],'City2')
    def test_ordinary_bots_do_not_invoke_the_experimental_check(self):
        b=Bot.__new__(Bot);self.assertFalse(b.donor_should_wait(None,None,None,None,None))

if __name__=='__main__':unittest.main()
