#!/usr/bin/env python3
"""Exercise source, payload and attribution checks without network access."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from fetch_native import REPOS, tree_digest
from native_notices import ACADOS_COMMIT, QPOASES_COMMIT, bundle_qpoases_source, collect_source
from stage_native import ALLOWED, HERE, ROOT, dependencies, files, inspect


class NativeChecks(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)

    def test_clean_sdk_identity(self):
        self.assertEqual(ROOT, 'opt/xgc/acados')
        self.assertFalse((HERE / 'xgc2_acadosConfig.cmake').exists())
        cfg = (HERE / 'xgc_acadosConfig.cmake').read_text()
        self.assertIn('xgc_acados::acados', cfg)
        self.assertIn('macro(xgc_acados_require)', cfg)
        self.assertIn('"/opt/xgc/acados"', cfg)
        self.assertNotIn('xgc2', cfg.lower())
        self.assertNotIn('acados_vendor', cfg.lower())
        ver = (HERE / 'xgc_acadosConfigVersion.cmake').read_text()
        self.assertIn('set(PACKAGE_VERSION "0.6.0")', ver)
        self.assertNotIn('xgc2', ver.lower())

    def test_license_revision(self):
        pins = {row[0]: row[-2] for row in REPOS}
        self.assertEqual(pins['acados'], ACADOS_COMMIT)
        self.assertEqual(pins['qpoases'], QPOASES_COMMIT)
        (self.base / 'LICENSE').write_text('different')
        with self.assertRaisesRegex(SystemExit, 'hash drift'):
            collect_source(self.base, self.base / 'notices', self.base / 'sources')

    def test_content_and_modes(self):
        f = self.base / 'native'
        f.write_text('data')
        before = tree_digest(self.base)
        f.chmod(0o755)
        self.assertNotEqual(before, tree_digest(self.base))
        f.chmod(0o644)
        f.write_text('modified')
        self.assertNotEqual(before, tree_digest(self.base))

    def test_no_injected_entries(self):
        (self.base / 'lib').mkdir()
        (self.base / 'lib/extra.so').touch()
        with self.assertRaisesRegex(ValueError, 'extra.so'):
            inspect(self.base, 'arm64')
        (self.base / 'lib/redirect').symlink_to('extra.so')
        self.assertRaises(ValueError, files, self.base)
        self.assertRaises(ValueError, tree_digest, self.base)

    def test_dependencies(self):
        self.assertEqual(dependencies({'libm.so.6', 'libc.so.6'}, 'noble'), 'libc6')
        self.assertRaises(ValueError, dependencies, {'libunexpected.so'}, 'bionic')
        self.assertIn('lib/libqpOASES_e.so', ALLOWED)

    def test_matching_source_archive(self):
        src = self.base / 'source'
        src.mkdir()
        (src / 'LICENSE.txt').write_text('license')
        (src / 'CMakeLists.txt').write_text('project(qpOASES C)')
        for name in ('src/QProblem.c', 'include/qpOASES_e.h'):
            (src / name).parent.mkdir()
            (src / name).write_text('int example;')
        first = bundle_qpoases_source(src, self.base / 'first')
        second = bundle_qpoases_source(src, self.base / 'second')
        self.assertEqual(first['archive_sha256'], second['archive_sha256'])
        self.assertEqual(first['schema'], 'xgc.acados-corresponding-source.v1')
        self.assertEqual(first['dynamic_relinking']['consumer'], 'opt/xgc/acados/lib/libacados.so')
        self.assertEqual(first['dynamic_relinking']['replacement_library'], 'opt/xgc/acados/lib/libqpOASES_e.so')
        (src / 'src/QProblem.c').write_text('int replacement;')
        third = bundle_qpoases_source(src, self.base / 'third')
        self.assertNotEqual(first['archive_sha256'], third['archive_sha256'])


if __name__ == '__main__':
    unittest.main()
