"""Excel exports carry plain numbers, never formulas (decision 15): a reader that does not recalculate
(a viewer, a script, openpyxl) must see the same totals as the screen."""
from __future__ import annotations

import re
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.utils import column_index_from_string

SUM = re.compile(r"^=SUM\(([A-Z]+)(\d+):([A-Z]+)(\d+)\)$")


def replace_sum_formulas(path: Path) -> int:
    """Replace every =SUM(A1:B2) cell with the sum of the numbers in its range; any other formula is an
    error. Returns the number of cells replaced. Used on the counter's report, which writes BUILDING TOTAL
    as a formula (docs/beta/counter is kept byte-exact, so the fix is applied here)."""
    wb = load_workbook(path)
    replaced = 0
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                if c.data_type != "f":
                    continue
                m = SUM.match(str(c.value).replace("$", ""))
                if not m:
                    raise ValueError(f"Unsupported formula in {ws.title}!{c.coordinate}: {c.value}")
                c1, r1, c2, r2 = column_index_from_string(m[1]), int(m[2]), column_index_from_string(m[3]), int(m[4])
                total = 0
                for rr in range(r1, r2 + 1):
                    for cc in range(c1, c2 + 1):
                        v = ws.cell(rr, cc).value
                        if isinstance(v, (int, float)) and not isinstance(v, bool):
                            total += v
                c.value = total
                replaced += 1
    wb.save(path)
    return replaced
