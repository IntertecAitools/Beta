"""Convert DWG to DXF using a separately installed ODA File Converter.
The converter is not bundled; verify licensing and deployment rights separately.
"""
from __future__ import annotations
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def convert(source: Path, output_dir: Path, converter: str | None = None) -> Path:
    source = source.resolve()
    if not source.is_file() or source.suffix.lower() != ".dwg":
        raise ValueError("Input must be an existing .dwg file")
    output_dir.mkdir(parents=True, exist_ok=True)
    executable = converter or os.environ.get("ODA_FILE_CONVERTER") or shutil.which("ODAFileConverter")
    if not executable:
        raise RuntimeError("DWG conversion is not configured. Install ODA File Converter, verify its licence, and set ODA_FILE_CONVERTER to the executable path.")
    if not Path(executable).is_file() and shutil.which(str(executable)) is None:
        raise RuntimeError(f"Configured ODA File Converter executable was not found: {executable}")

    # ODA CLI operates on folders, so isolate the source and output per request.
    with tempfile.TemporaryDirectory(prefix="beta-dwg-") as temp:
        input_dir = Path(temp) / "input"
        converted_dir = Path(temp) / "converted"
        input_dir.mkdir()
        converted_dir.mkdir()
        staged = input_dir / source.name
        shutil.copy2(source, staged)
        command = [str(executable), str(input_dir), str(converted_dir), "ACAD2018", "DXF", "0", "1"]
        completed = subprocess.run(command, capture_output=True, text=True, timeout=180, check=False)
        candidates = list(converted_dir.glob("*.dxf"))
        if completed.returncode != 0 or not candidates:
            detail = (completed.stderr or completed.stdout or "No DXF output was produced").strip()
            raise RuntimeError(f"ODA File Converter failed (exit {completed.returncode}): {detail[:1200]}")
        destination = output_dir / f"{source.stem}.converted.dxf"
        shutil.copy2(candidates[0], destination)
        return destination


if __name__ == "__main__":
    if len(sys.argv) not in {3, 4}:
        print("Usage: python convert_dwg.py input.dwg output_directory [ODAFileConverter.exe]", file=sys.stderr)
        raise SystemExit(2)
    try:
        print(convert(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3] if len(sys.argv) == 4 else None))
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(1)
