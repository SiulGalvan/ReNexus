r"""Pruebas. Las unitarias corren sin firmware. La de integración necesita un Update.img 2.7 oficial:
  HRR_TEST_IMG=ruta\Update.img python -m unittest discover -s tests -v"""
import hashlib, lzma, os, sqlite3, sys, tempfile, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from hrrescue import core


class FakeFs:
    bs = 1024

    def __init__(self, runs):
        self._runs = runs

    def free_runs(self):
        return list(self._runs)


class Unit(unittest.TestCase):
    def mkdb(self, tables=('rigs', 'blocks', 'settings')):
        f = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
        f.close()
        c = sqlite3.connect(f.name)
        for t in tables:
            c.execute('create table %s (a)' % t)
        c.execute('insert into rigs values (1)') if 'rigs' in tables else None
        c.commit(); c.close()
        self.addCleanup(os.remove, f.name)
        return f.name

    def test_db_ok(self):
        self.assertTrue(core.check_db(self.mkdb())[0])

    def test_db_missing_tables(self):
        self.assertFalse(core.check_db(self.mkdb(('x',)))[0])

    def test_db_garbage(self):
        f = tempfile.NamedTemporaryFile(delete=False); f.write(b'x' * 5000); f.close()
        self.addCleanup(os.remove, f.name)
        self.assertFalse(core.check_db(f.name)[0])

    def test_plan_needs_option(self):
        with self.assertRaises(core.Fail):
            core.plan(core.Options(), 'id', core.HOOK_ANCHOR_A + core.HOOK_ANCHOR_B, None)

    def test_plan_wrong_runevil(self):
        with self.assertRaises(core.Fail):
            core.plan(core.Options(wipe=True), 'id', b'#!/bin/sh\necho hi\n', None)

    def test_plan_already_patched(self):
        with self.assertRaises(core.Fail):
            core.plan(core.Options(wipe=True), 'id', core.HOOK_ANCHOR_A + core.HOOK_ANCHOR_B + b'hr-rescue', None)

    def test_plan_files(self):
        rv = b'x\n' + core.HOOK_ANCHOR_A + b'y\n' + core.HOOK_ANCHOR_B + b'z\n'
        files, links, unlinks = core.plan(core.Options(wipe=True, net='ncm'), 'id', rv, None)
        self.assertIn('/usr/Evil/rescue/wipe', files)
        self.assertIn('/usr/Evil/rescue/noevil', files)
        self.assertEqual(len(links), 2)
        self.assertEqual(unlinks, [core.EVIL_WANTS])
        new = files['/usr/Evil/Scripts/runevil'][0]
        self.assertEqual(new.count(core.HOOK_B), 1)

    def test_plan_wipe_only_keeps_evil(self):
        rv = core.HOOK_ANCHOR_A + core.HOOK_ANCHOR_B
        files, links, unlinks = core.plan(core.Options(wipe=True), 'id', rv, None)
        self.assertNotIn('/usr/Evil/rescue/noevil', files)
        self.assertEqual(unlinks, [])

    def test_split_db_fragmented(self):
        data = b'a' * (3 << 20)
        parts = core.split_db(FakeFs([2048, 2048, 2048]), data)    # 3 x 2 MiB libres
        self.assertEqual(b''.join(parts), data)
        self.assertTrue(all(len(p) <= (2 << 20) for p in parts))

    def test_split_db_no_space(self):
        with self.assertRaises(core.Fail):
            core.split_db(FakeFs([100]), b'a' * (3 << 20))


@unittest.skipUnless(os.environ.get('HRR_TEST_IMG'), 'define HRR_TEST_IMG con un Update.img 2.7')
class Integration(unittest.TestCase):
    def test_build_and_validate(self):
        raw = open(os.environ['HRR_TEST_IMG'], 'rb').read()
        new, info = core.patch(raw, core.Options(wipe=True, net='ncm'))
        rep = core.validate(new, info=info, base_raw=raw)
        self.assertTrue(rep.valid, rep.text())
        bad = bytearray(new); bad[len(bad) // 2] ^= 0xFF
        self.assertFalse(core.validate(bytes(bad), deep=False).valid)


if __name__ == '__main__':
    unittest.main()
