import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
from PIL import Image
import city_security as cs
from civbot import Bot,Frame


def city(i=1,owner=1,x=5,**kw):
    return dict(id=i,owner=owner,x=x,y=5,name='Rome' if i==1 else 'Antium',
                size=2,disorder=False,production=2,shields=0,**kw)

def unit(i,x=5,kind='Phalanx'):
    return dict(id=i,x=x,y=5,type=kind,defence=2)


class CaptureSecurityTests(unittest.TestCase):
    def test_capture_is_owner_transition_not_founding(self):
        s=cs.Security();self.assertEqual(s.observe([city(owner=2)],1,1),[])
        events=s.observe([city(),city(2,x=10)],1,2)
        self.assertEqual(len(events),1);self.assertTrue(s.recent(city()))
        self.assertFalse(s.recent(city(2,x=10)))
        s.observe([city(owner=3)],1,3);self.assertFalse(s.captures)

    def test_capture_expires_and_disappearance_is_loss(self):
        s=cs.Security();s.observe([city(owner=2)],1,1);s.observe([city()],1,2)
        s.observe([city()],1,22);self.assertFalse(s.captures)
        s.observe([city(owner=2)],1,23);s.observe([city()],1,24)
        s.observe([],1,25);self.assertFalse(s.captures)

    def test_catapult_is_not_dedicated_guard(self):
        self.assertEqual([u['id'] for u in cs.guards(city(),[unit(1),unit(2,kind='Catapult')])],[1])

    def test_reinforcements_preserve_donor_minimum_and_do_not_double_assign(self):
        s=cs.Security();a=city();b=city(2,x=8);c=city(3,x=9)
        s.captures={cs.key(b):1,cs.key(c):1}
        units=[unit(1),unit(2),unit(3)]
        assignments=s.allocate([a,b,c],units,{cs.key(b):2,cs.key(c):2},
                              {cs.key(a):2,cs.key(b):2,cs.key(c):2},lambda a,b:abs(a[0]-b[0]))
        self.assertEqual(len(assignments),1)
        self.assertEqual(len(s.allocate([a,b,c],units,{},
             {cs.key(a):2,cs.key(b):2,cs.key(c):2},lambda a,b:1)),1)

    def test_lost_target_releases_assignment(self):
        s=cs.Security();s.assignments={1:cs.key(city())}
        self.assertEqual(s.allocate([], [unit(1)],{},{},lambda a,b:1),{})

    def test_real_native_quote(self):
        path=Path(__file__).parent/'tests/fixtures/defender_buy_quote.png'
        f=Frame(Image.open(path).convert('RGB'))
        quote=cs.buy_quote(f)
        self.assertEqual((quote['unit'],quote['cost'],quote['treasury']),('Phalanx',0,684))
        self.assertIsNone(cs.buy_quote(Frame(Image.new('RGB',(320,200)))))

    def buyer(self,gold=100,cost=60):
        b=Bot.__new__(Bot);b.hwnd=1;b.turns_seen={1};b.recorder=Mock();b.want_change=False
        c=city();result=dict(c,shields=20)
        before=SimpleNamespace(cities=lambda me:[c],unit_type=lambda n:dict(name='Phalanx'),gold=lambda me:gold)
        after=SimpleNamespace(cities=lambda me:[result],gold=lambda me:gold-cost)
        b.snap=Mock(side_effect=[before,before,after]);b.grab=Mock(return_value=Mock(is_city_screen=lambda:True))
        b.press=Mock();b.select_item=Mock(return_value=True)
        b.snapshot=Mock()
        quote=dict(unit='Phalanx',cost=cost,treasury=gold,items=[('Yes',109,108),('No',117,108)])
        return b,c,quote

    def test_purchase_requires_matching_quote_and_verifies_debit(self):
        b,c,q=self.buyer()
        with patch('city_security.winio.click'),patch('city_security.time.sleep'),patch('city_security.production.read_menu',return_value=('ROME',[('Phalanx',10,1)])),patch('city_security.buy_quote',return_value=q):
            b.buy_security_defender(b.grab(),c,1)
        events=b.recorder.event.call_args_list
        self.assertEqual(events[-1].args[0],'defender_production_purchased')
        self.assertTrue(events[-1].kwargs['verified'])

    def test_zero_cost_or_mismatched_quote_never_confirms_purchase(self):
        for changes in (dict(cost=0),dict(treasury=999),dict(unit='Militia')):
            b,c,q=self.buyer();q.update(changes)
            with patch('city_security.winio.click'),patch('city_security.time.sleep'),patch('city_security.production.read_menu',return_value=('ROME',[('Phalanx',10,1)])),patch('city_security.buy_quote',return_value=q):
                b.buy_security_defender(b.grab(),c,1)
            self.assertEqual(b.select_item.call_count,1)

    def test_unaffordable_quote_falls_back_without_spending(self):
        b,c,q=self.buyer(gold=5);b.snap.side_effect=None
        b.snap.return_value=SimpleNamespace(cities=lambda me:[c],unit_type=lambda n:dict(name='Phalanx'),gold=lambda me:5)
        with patch('city_security.winio.click'),patch('city_security.time.sleep'),patch('city_security.production.read_menu',return_value=('ROME',[('Phalanx',10,1)])),patch('city_security.buy_quote',return_value=q):
            b.buy_security_defender(b.grab(),c,1)
        self.assertTrue(all(call.args[2]!='Yes' for call in b.select_item.call_args_list))
        self.assertEqual(b.select_item.call_count,2) # initial quote, then restore strongest build

    def test_new_capture_keeps_its_defender_and_routes_assigned_help(self):
        b=Bot.__new__(Bot);b.city_security=cs.Security();c=city()
        b.city_security.captures={cs.key(c):1};b.scout_ids={1};b.reinforce={1:'old'}
        b.turns_seen={1};b.recorder=Mock();b.march_keys=Mock(return_value=['kp6'])
        s=SimpleNamespace(cities=lambda me:[c])
        self.assertEqual(b.security_order(s,1,unit(1),c,(5,5),{(5,5)},None),['f'])
        b.city_security.assignments={1:cs.key(c)}
        self.assertEqual(b.security_order(s,1,unit(1,x=3),None,(3,5),{(5,5)},None),['kp6'])
        b.march_keys.assert_called_once()

    def test_failed_debit_check_does_not_claim_verified_purchase(self):
        b,c,q=self.buyer()
        before=SimpleNamespace(cities=lambda me:[c],unit_type=lambda n:dict(name='Phalanx'),gold=lambda me:100)
        b.snap.side_effect=[before,before,before]
        with patch('city_security.winio.click'),patch('city_security.time.sleep'),patch('city_security.production.read_menu',return_value=('ROME',[('Phalanx',10,1)])),patch('city_security.buy_quote',return_value=q):
            b.buy_security_defender(b.grab(),c,1)
        self.assertFalse(b.recorder.event.call_args.kwargs['verified'])


if __name__=='__main__':unittest.main()
