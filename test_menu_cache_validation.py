import unittest
from tools.validate_menu_cache import pair_result,assess


class ValidationGateTests(unittest.TestCase):
    def row(self,seconds=100,**changes):
        r=dict(valid=True,start_fingerprint='state',save_sha256='save',map_sha256='map',turns=20,
               seed=42,instrumentation='disabled',active_seconds=seconds,final={},decisions=[])
        r.update(changes);return r

    def test_matching_complete_unprofiled_pair_measures_reduction(self):
        r=pair_result(self.row(),self.row(80))
        self.assertTrue(r['valid']);self.assertAlmostEqual(r['reduction'],.2)

    def test_unmatched_seed_state_horizon_or_profiled_run_cannot_win(self):
        for change in (dict(seed=43),dict(start_fingerprint='other'),dict(turns=19),dict(instrumentation='profiled'),dict(valid=False)):
            r=pair_result(self.row(),self.row(1,**change))
            self.assertFalse(r['valid']);self.assertIsNone(r['reduction'])

    def pairs(self,early=(.1,.12,.08),late=(.2,.1,.15)):
        return [dict(position=p,result=dict(valid=True,reduction=x)) for p,values in (('early',early),('late',late)) for x in values]

    def test_complete_positive_replication_can_pass(self):
        r=assess(self.pairs());self.assertTrue(r['complete']);self.assertTrue(r['passed_practical_gate'])

    def test_incomplete_or_censored_replication_cannot_pass(self):
        pairs=self.pairs();self.assertFalse(assess(pairs[:-1])['passed_practical_gate'])
        pairs[0]['result']['valid']=False
        self.assertFalse(assess(pairs)['passed_practical_gate'])

    def test_small_or_workload_specific_gains_fail_predeclared_gate(self):
        self.assertFalse(assess(self.pairs(early=(.01,.02,.01),late=(.01,.02,.01)))['passed_practical_gate'])
        self.assertFalse(assess(self.pairs(early=(-.1,-.1,-.1)))['passed_practical_gate'])


if __name__=='__main__':unittest.main()
