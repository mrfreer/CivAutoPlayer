import unittest
from types import SimpleNamespace
import huts
import village_trial


class VillageTrackingTests(unittest.TestCase):
    def state(self,x=5,gold=0,techs=('A',),units=True,cities=()):
        roster=[dict(id=1,type='Militia',x=x,y=5)] if units else []
        return SimpleNamespace(units=lambda me:roster,gold=lambda me:gold,
            techs=lambda me:list(techs),cities=lambda me:[dict(x=c[0],y=c[1]) for c in cities])

    def tracker(self):
        t=huts.Tracker();s=self.state();t.observe(s,1,0)
        t.sightings({(4,5)},0)
        t.order(1,(5,5),(4,5),{(4,5)},s,1,0)
        return t

    def test_sighting_survives_scrolling_but_arrival_consumes_it_once(self):
        t=self.tracker();t.sightings(set(),1)
        self.assertIn((4,5),t.known)
        t.observe(self.state(x=4),1,1,settled=True)
        t.observe(self.state(x=4),1,1,settled=True)
        visits=[e for e in t.events if e['kind']=='tribal_hut_visit']
        self.assertEqual(len(visits),1);self.assertTrue(visits[0]['confirmed_contact'])
        self.assertNotIn((4,5),t.known)
        t.sightings({(4,5)},2);self.assertNotIn((4,5),t.known)

    def test_planning_an_entry_does_not_claim_a_visit(self):
        t=self.tracker();t.observe(self.state(),1,1,settled=True)
        self.assertFalse(any(e['kind']=='tribal_hut_visit' for e in t.events))

    def test_cached_location_is_not_claimed_as_confirmed_hut_contact(self):
        t=self.tracker();t.order(1,(5,5),(4,5),set(),self.state(),1,1)
        t.observe(self.state(x=4),1,1,settled=True)
        visit=next(e for e in t.events if e['kind']=='tribal_hut_visit')
        self.assertFalse(visit['confirmed_contact'])

    def test_changes_are_associated_not_automatically_attributed_rewards(self):
        t=self.tracker();t.observe(self.state(x=4,gold=50,techs=('A','B')),1,0)
        t.notice('A scroll of ancient wisdom!',0)
        t.observe(self.state(x=4,gold=50,techs=('A','B')),1,0,settled=True)
        outcome=next(e for e in t.events if e['kind']=='tribal_hut_outcome')
        self.assertEqual(outcome['changes']['gold_delta'],50)
        self.assertEqual(outcome['changes']['new_technologies'],['B'])
        self.assertIn('technology_notice',outcome['notices'])
        self.assertEqual(outcome['attribution'],'associated_changes_not_isolated_causation')

    def test_new_city_at_ordered_hut_can_confirm_entry_without_remaining_unit(self):
        t=self.tracker();t.observe(self.state(units=False,cities=((4,5),)),1,1,settled=True)
        self.assertEqual(sum(e['kind']=='tribal_hut_visit' for e in t.events),1)
        outcome=next(e for e in t.events if e['kind']=='tribal_hut_outcome')
        self.assertEqual(outcome['changes']['new_cities'],[(4,5)])

    def test_repeated_native_tick_does_not_confirm_a_unit_loss(self):
        t=self.tracker();t.observe(self.state(x=4),1,0,settled=True)
        for _ in range(5):t.observe(self.state(units=False),1,1)
        self.assertFalse(any(e['kind']=='tribal_hut_unit_missing' for e in t.events))
        t.observe(self.state(units=False),1,2)
        self.assertEqual(sum(e['kind']=='tribal_hut_unit_missing' for e in t.events),1)

    def test_summary_separates_plans_inputs_arrivals_and_confirmed_contacts(self):
        events=[dict(type='tribal_hut_entry_order',elapsed_turns=0),
                dict(type='tribal_hut_entry_order',elapsed_turns=0),
                dict(type='tribal_hut_entry_input',elapsed_turns=0),
                dict(type='tribal_hut_visit',elapsed_turns=1,visit_id='one',confirmed_contact=False),
                dict(type='tribal_hut_visit',elapsed_turns=1,visit_id='two',confirmed_contact=True)]
        r=village_trial.summarize(events,10)
        self.assertEqual((r['entry_plans'],r['entry_inputs'],r['arrivals_at_hut_locations'],r['confirmed_contacts']),(2,1,2,1))

    def test_summary_includes_exact_native_endpoint_without_using_event_ordinal(self):
        events=[dict(type='observation',turn=11,observation=dict(year=-3800,clock=dict(elapsed_turns=10),metrics=dict(cities=2))),
                dict(type='tribal_hut_visit',turn=11,elapsed_turns=10,visit_id='one',confirmed_contact=True),
                dict(type='tribal_hut_visit',turn=12,elapsed_turns=11,visit_id='later',confirmed_contact=True)]
        r=village_trial.summarize(events,10)
        self.assertEqual(r['confirmed_contacts'],1);self.assertEqual(r['final_elapsed'],10)
        self.assertEqual(r['final_metrics']['cities'],2)
