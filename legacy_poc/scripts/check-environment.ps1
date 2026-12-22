$ErrorActionPreference = 'Stop'
Write-Host "Node:"; node --version
Write-Host "npm:"; npm --version
Write-Host "Python:"; python --version
Write-Host "Checking Python dependencies..."
python -c "import ezdxf, fitz, openpyxl, pytesseract, PIL; print('ezdxf', ezdxf.__version__, '| PyMuPDF', fitz.VersionBind, '| openpyxl', openpyxl.__version__, '| pytesseract', pytesseract.__version__, '| Pillow', PIL.__version__)"
if (Get-Command tesseract -ErrorAction SilentlyContinue) { Write-Host "Tesseract: available" } else { Write-Host "Tesseract: optional - install it to enable scanned-PDF OCR" }
if (Get-Command ODAFileConverter -ErrorAction SilentlyContinue) { Write-Host "ODA File Converter: available" } else { Write-Host "ODA File Converter: optional - configure it to enable DWG conversion" }
Write-Host "Environment checks passed. Run npm install, then npm run dev."
