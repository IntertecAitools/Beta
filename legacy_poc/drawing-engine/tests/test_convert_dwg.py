import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from convert_dwg import convert


class DwgConverterTests(unittest.TestCase):
    def test_missing_converter_is_reported_clearly(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / 'plan.dwg'
            source.write_bytes(b'AC1032')
            with self.assertRaisesRegex(RuntimeError, 'Configured ODA File Converter executable was not found'):
                convert(source, root / 'out', str(root / 'missing-ODAFileConverter.exe'))

    def test_non_dwg_input_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / 'plan.dxf'
            source.write_text('not a DWG')
            with self.assertRaisesRegex(ValueError, 'existing .dwg file'):
                convert(source, Path(folder) / 'out', str(Path(folder) / 'missing.exe'))


if __name__ == '__main__':
    unittest.main()
