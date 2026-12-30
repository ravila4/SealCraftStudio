import os
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cff_outline


class CffTests(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("SEALCRAFT_FONTTOOLS_PYTHON") or os.environ.get("SEALLIB_FONTTOOLS_PYTHON"), "Set the existing fontTools interpreter")
    def test_seal_sans_cubic(self):
        raw = (Path(__file__).resolve().parents[1] / "assets/SealSans-Regular_v1.otf").read_bytes()
        result = cff_outline.extract(raw, [0x3D068, 0x738B])
        self.assertEqual(result["file"]["sha256"], "f4bd309fd421b158da4a18295354a21efc12090b54c30601da705dd4db4c6d63")
        self.assertIn("C", result["outlines"]["249960"]["svg"]["centeredPathD"])
        self.assertNotIn("29579", result["outlines"])
        self.assertEqual(result["outlines"]["249960"]["provenance"]["originKind"], "local_cff_outline")

    def test_request_bounds(self):
        with self.assertRaises(ValueError):
            cff_outline.extract(b"", [0x3D068])
        with self.assertRaises(ValueError):
            cff_outline.extract(b"font", [0x110000])
