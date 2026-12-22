# Drawing processing adapters

The application keeps CAD/PDF processing separate from the React and Node.js UI/API. Extraction is evidence for engineering review; it is not an approved bill of quantities.

## PDF text and OCR

`extract_pdf.py` extracts selectable PDF text. For image-only pages it attempts OCR using Tesseract when `pytesseract`, Pillow and the Tesseract executable are available. Set `TESSERACT_CMD` to the executable path on Windows if it is not on `PATH`. Set `BETA_PDF_OCR=0` to disable OCR. The JSON reports the source (`SELECTABLE_TEXT`, `OCR`, or a warning state) and mean word confidence when available.

## DXF inventory and symbol mapping

`extract_dxf.py drawing.dxf [mapping.json]` inventories model-space entities, layers, block inserts, text and selected geometry. Optional JSON rules match exact block names and, when supplied, exact layer names (case-insensitive). Example:

```json
{
  "mapping_version": "1.0",
  "rules": [
    {
      "block_name": "BETA_CONFIRMED_BLOCK",
      "layer": "BETA_CONFIRMED_LAYER",
      "symbol_key": "BETA_ITEM_CODE",
      "description": "Engineer-confirmed symbol description",
      "rule_ref": "BETA-LEGEND-REV-A"
    }
  ]
}
```

The included `cad_symbol_mapping.example.json` intentionally contains no rules. Do not add mappings until they have been verified against Beta drawings and legends. Matched blocks create `REVIEW_REQUIRED` quantity candidates; no take-off is automatically approved.

## DWG conversion

`convert_dwg.py input.dwg output_directory [ODAFileConverter.exe]` invokes a separately installed ODA File Converter. The converter is not included in this repository. Confirm the applicable licence and redistribution/deployment rights before use. Set `ODA_FILE_CONVERTER` in the backend environment. The API converts to a temporary DXF, inventories it, saves the extraction result and removes the temporary converted file. The original DWG remains stored and hashed.

## Install and test

```powershell
python -m pip install -r requirements.txt
python -m unittest discover -s drawing-engine/tests -v
```

DWG conversion tests require a licensed, separately installed converter and a real DWG test drawing. No DWG converter or Beta drawing is bundled.
