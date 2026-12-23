import json, unittest
from pathlib import Path
import package  # Set up the shared prepare module path as in production.py.
from prepare import unpack
from forest_pk3 import verified, check_zip, PATH, PIN


class Forest(unittest.TestCase):
    def test_real_forest_and_mutations(self):
        path = Path('incoming/base.zip')
        files = unpack(path)
        m = json.loads(files['PRODUCTION_MANIFEST.json'])
        pk = verified(files, m)
        check_zip(path, 'DarkWolf_Rend2_Forest_Shadow_Clean_Production_Win64', pk)
        b = pk[PATH]
        self.assertEqual(len(b), 97145)
        self.assertTrue(pk.keys().isdisjoint(m['runtime_files_sha256']))
        for bad in ({}, {PATH:b''}, {PATH:b[:-1]}, {PATH.upper():b}, {**pk,'Main/extra.PK3':b}):
            with self.assertRaises(ValueError):
                verified(bad, m)
        for bad in ({}, {'unchanged_pk3':PIN}, {'accepted_test_pk3_sha256':{}}, {**m,'unchanged_pk3':{}}, {'accepted_test_pk3_sha256':{PATH:'0'*64}}):
            with self.assertRaises(ValueError):
                verified(pk, bad)


if __name__ == '__main__':
    unittest.main()
