"""Offline, labelled selection checks plus coverage of historical screenshots.

Historical final frames have no labelled active ID or blink sequence. They
measure evidence coverage, never identification accuracy.
"""
import argparse
import json
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))


class Results(unittest.TestResult):
    def __init__(self):
        super().__init__();self.rows=[]
    def addSuccess(self,test):
        super().addSuccess(test);self.rows.append(dict(case=test.id(),passed=True))
    def addFailure(self,test,err):
        super().addFailure(test,err);self.rows.append(dict(case=test.id(),passed=False,error=self._exc_info_to_string(err,test)))
    def addError(self,test,err):
        super().addError(test,err);self.rows.append(dict(case=test.id(),passed=False,error=self._exc_info_to_string(err,test)))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=ROOT/'build/identity-benchmark-20261022.json')
    args=parser.parse_args()
    suite=unittest.defaultTestLoader.loadTestsFromNames(['test_unit_selection','test_unit_identity','test_unit_registry'])
    result=Results();suite.run(result)
    audit=json.loads((ROOT/'build/identity-panel-audit-20261022.json').read_text())
    report=dict(schema_version=1,labelled_checks=result.rows,passed=sum(r['passed'] for r in result.rows),
                total=len(result.rows),historical_evidence=dict(screenshots=audit['screenshots'],
                readable_type_and_moves=audit['exact_type_and_moves'],active_id_ground_truth_available=False,
                live_blink_bursts_available=False),
                interpretation='Checks combine controlled perturbations of a saved map, matching fixtures and controller regressions. Passing is not a measured live-game identification success rate.')
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(report,indent=2))
    print(json.dumps({k:v for k,v in report.items() if k!='labelled_checks'},indent=2))
    return 0 if result.wasSuccessful() else 1


if __name__=='__main__':raise SystemExit(main())
