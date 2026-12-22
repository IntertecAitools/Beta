import json
import tempfile
import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import ezdxf
from extract_dxf import extract


class DxfMappingTests(unittest.TestCase):
    def test_exact_block_mapping_is_a_review_suggestion_not_approval(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            drawing = folder / "sample.dxf"
            mapping = folder / "mapping.json"
            doc = ezdxf.new()
            doc.blocks.new(name="BETA_SENSOR")
            doc.modelspace().add_blockref("BETA_SENSOR", (10, 20), dxfattribs={"layer": "SENSORS"})
            doc.saveas(drawing)
            mapping.write_text(json.dumps({"rules": [{"block_name": "BETA_SENSOR", "layer": "SENSORS", "symbol_key": "SENSOR-01", "description": "Sensor"}]}))
            result = extract(drawing, mapping)
            self.assertEqual(result["classification_status"], "REVIEW_REQUIRED")
            self.assertEqual(result["symbol_suggestions"][0]["quantity_candidate"], 1)
            self.assertEqual(result["symbol_suggestions"][0]["status"], "REVIEW_REQUIRED")

    def test_unmatched_block_remains_unclassified(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            drawing = folder / "sample.dxf"
            mapping = folder / "mapping.json"
            doc = ezdxf.new()
            doc.blocks.new(name="UNKNOWN")
            doc.modelspace().add_blockref("UNKNOWN", (0, 0))
            doc.saveas(drawing)
            mapping.write_text(json.dumps({"rules": [{"block_name": "KNOWN", "symbol_key": "X", "description": "Known"}]}))
            result = extract(drawing, mapping)
            self.assertEqual(result["classification_status"], "NOT_CLASSIFIED")
            self.assertEqual(result["symbol_suggestions"], [])


if __name__ == "__main__":
    unittest.main()
