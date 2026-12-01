import tempfile,unittest
from pathlib import Path
from tools.selection_memory_probe import infer


class ProbeInferenceTests(unittest.TestCase):
    def test_detects_slot_global_index_and_record_pointer(self):
        with tempfile.TemporaryDirectory(dir='build') as temp:
            folder=Path(temp);rows=[]
            for i,(civ,uid) in enumerate([(1,1),(1,4),(1,9),(2,4)]):
                raw=bytearray(65536+128)
                raw[65536+32]=uid
                raw[65536+64:65536+66]=(civ*128+uid).to_bytes(2,'little')
                raw[65536+96:65536+98]=(0x2000+(civ*128+uid)*12).to_bytes(2,'little')
                name=f'{i}.bin';(folder/name).write_bytes(raw)
                rows.append(dict(civ=civ,unit_id=uid,memory=name))
            report=infer(rows,folder)
            found={(r['relative_to_anchor'],r['width'],r['encoding']) for r in report['candidates']}
            self.assertIn((32,1,'unit_slot'),found)
            self.assertIn((64,2,'global_unit_index'),found)
            self.assertIn((96,2,'record_pointer_mod_65536'),found)
            pointer=next(r for r in report['candidates'] if r['relative_to_anchor']==96 and r['encoding']=='record_pointer_mod_65536')
            self.assertEqual(pointer['bias'],0x2000)
            self.assertEqual(report['status'],'discovery_only')

    def test_repeated_one_unit_is_not_validation(self):
        result=infer([dict(civ=1,unit_id=4,memory='not-read')]*10,Path('.'))
        self.assertEqual(result['status'],'insufficient_distinct_labels')
        self.assertEqual(result['candidates'],[])


if __name__=='__main__':unittest.main()
