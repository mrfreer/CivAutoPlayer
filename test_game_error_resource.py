from pathlib import Path
import tempfile
import unittest
import build_worker_bundle
import paired_comparison
import worker_agent
import json,hashlib


class GameErrorResourceTests(unittest.TestCase):
    def test_worker_integrity_check_rejects_old_package_missing_error_resource(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent/'build') as tmp:
            root=Path(tmp)
            for name in ('Civ Auto Player.exe','dosbox/DOSBox.exe','dosbox/SDL.dll','dosbox/SDL_net.dll','game/CIV.EXE','dosbox-base.conf'):
                p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b'fixture')
            with self.assertRaisesRegex(ValueError,'game/ERROR.TXT'):worker_agent.check(root)
            (root/'game/ERROR.TXT').write_bytes(b'*NOWATER\nWater required\n')
            manifest=dict(version='fixture',sha256={p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob('*') if p.is_file()})
            (root/'package-manifest.json').write_text(json.dumps(manifest))
            self.assertEqual(worker_agent.check(root)['version'],'fixture')

    def test_packages_and_comparisons_preserve_and_fingerprint_error_messages(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent/'build') as tmp:
            root=Path(tmp);source=root/'source';source.mkdir()
            data=b'*NOWATER\nThis square has no access to water.\n'
            (source/'ERROR.TXT').write_bytes(data)
            (source/'CIV.EXE').write_bytes(b'executable fixture')
            (source/'CIVIL0.SVE').write_bytes(b'private save')
            (source/'CIVIL0.MAP').write_bytes(b'private map')
            (source/'CHKLIST.CPS').write_bytes(b'generated checksum')
            package=root/'package';package.mkdir()
            build_worker_bundle.copy_game_files(source,package)
            self.assertEqual((package/'ERROR.TXT').read_bytes(),data)
            self.assertFalse((package/'CIVIL0.SVE').exists())
            comparison=root/'comparison';paired_comparison.copy_game_assets(package,comparison)
            self.assertEqual((comparison/'ERROR.TXT').read_bytes(),data)
            old=paired_comparison.game_hashes(comparison)
            self.assertIn('ERROR.TXT',old)
            (comparison/'ERROR.TXT').write_bytes(b'corrupted resource')
            self.assertNotEqual(paired_comparison.game_hashes(comparison)['ERROR.TXT'],old['ERROR.TXT'])


if __name__=='__main__':unittest.main()
