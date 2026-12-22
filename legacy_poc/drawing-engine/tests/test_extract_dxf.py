import tempfile
import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import ezdxf

from extract_dxf import extract


class ExtractDxfTests(unittest.TestCase):
    def test_inventories_blocks_text_and_geometry_without_classifying(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "sample.dxf"
            doc = ezdxf.new("R2010")
            block = doc.blocks.new(name="BETA_PD_BLOCK")
            block.add_circle((0, 0), radius=2)
            msp = doc.modelspace()
            msp.add_blockref("BETA_PD_BLOCK", (10, 20, 0), dxfattribs={"layer": "LIGHTING"})
            msp.add_text("ROOM-101", dxfattribs={"insert": (2, 3), "layer": "ANNOTATION"})
            msp.add_line((0, 0), (5, 5), dxfattribs={"layer": "WALL"})
            doc.saveas(path)

            result = extract(path)

            self.assertEqual(result["modelspace_entity_count"], 3)
            self.assertEqual(result["block_insert_counts"], {"BETA_PD_BLOCK": 1})
            self.assertEqual(result["classification_status"], "NOT_CLASSIFIED")
            insert = next(item for item in result["entities"] if item["type"] == "INSERT")
            self.assertEqual(insert["insert"], [10.0, 20.0, 0.0])
            text = next(item for item in result["entities"] if item["type"] == "TEXT")
            self.assertEqual(text["text"], "ROOM-101")


if __name__ == "__main__":
    unittest.main()
