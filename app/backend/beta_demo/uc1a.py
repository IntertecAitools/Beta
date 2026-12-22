"""UC1A quantity take-off.

Wraps the existing legend-based counter in docs/beta/counter (reused, not rewritten):
upload limits from upload_limits_proposal.csv, background processing with progress per file,
legend per drawing, symbol selection, per-level and building totals, Excel report (the counter's
own writer), and a drawing view that highlights counted symbols.

PDF: rejected with a clear message (the stand-in PDFs have no text layer).
DWG: goes through a pluggable DrawingConverter; the default one is "not configured". Nothing is faked.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import shutil
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import BinaryIO, Protocol

import pandas as pd
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel

from .db import Database
from .repository import DataRepository

MB = 1024 * 1024
DRAWING_EXTS = (".dxf", ".dwg", ".pdf")
TERMINAL = {"done", "failed", "unsupported", "needs_conversion", "rejected", "needs_review"}


# ------------------------------------------------------------------ limits

@dataclass
class Limits:
    per_file_bytes: dict[str, int]
    max_files_per_set: int
    max_set_bytes: int
    max_session_bytes: int
    source: str = "upload_limits_proposal.csv (proposal, pending Beta)"
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return dict(per_file_mb={k: v / MB for k, v in self.per_file_bytes.items()},
                    max_files_per_set=self.max_files_per_set, max_set_mb=self.max_set_bytes / MB,
                    max_session_mb=self.max_session_bytes / MB, source=self.source, notes=self.notes,
                    accepted=list(DRAWING_EXTS))


def _mb(text: str) -> int:
    m = re.search(r"(\d+(?:\.\d+)?)\s*MB", str(text))
    if not m:
        raise ValueError(f"No MB value in {text!r}")
    return int(float(m.group(1)) * MB)


def parse_limits(df: pd.DataFrame) -> Limits:
    rows = {r.item: r.proposed_limit for r in df.itertuples()}
    dwg, pdf = _mb(rows["One DWG file"]), _mb(rows["One PDF file"])
    set_text = rows["One building set in a single upload"]
    files = re.search(r"(\d+)\s*files", set_text)
    if not files:
        raise ValueError(f"No file count in {set_text!r}")
    return Limits(
        per_file_bytes={".dwg": dwg, ".dxf": dwg, ".pdf": pdf},
        max_files_per_set=int(files.group(1)), max_set_bytes=_mb(set_text),
        max_session_bytes=_mb(rows["One upload session"]),
        notes=["DXF uses the DWG per-file limit; the proposal has no DXF row (INT-07).",
               "1 MB = 1,048,576 bytes.",
               "An upload session = one demo user's uploads since the app started."],
    )


def over_limit_message(size: int, limit: int, ext: str, source: str) -> str:
    """Exact figures, so a file one byte over never reads "50.0 MB ... limit 50 MB"."""
    over = size - limit
    return (f"File too large: {size:,} bytes ({size / MB:.2f} MB). The limit for {ext} files is {limit / MB:g} MB "
            f"= {limit:,} bytes; this file is {over:,} byte{'s' if over != 1 else ''} over ({source}).")


class LimitError(Exception):
    pass


# ------------------------------------------------------------------ DWG conversion (pluggable)

class DrawingConverter(Protocol):
    name: str

    def convert(self, src: Path, out_dir: Path) -> Path:
        """Convert a DWG to DXF in out_dir and return the DXF path."""


class ConversionNotConfigured(Exception):
    pass


class NotConfiguredConverter:
    name = "not configured"

    def convert(self, src: Path, out_dir: Path) -> Path:
        raise ConversionNotConfigured(
            "DWG needs a conversion step to DXF with a licensed DWG library (for example ODA). "
            "Conversion step not configured in this demo, so this file was not read. "
            "Save the drawing as DXF (AutoCAD 2018 format) and upload the DXF.")


# ------------------------------------------------------------------ counter and PDF helpers

_COUNTERS: dict[Path, object] = {}


def load_counter(repo: DataRepository):
    """Import docs/beta/counter/symbol_counter.py by path (once per path)."""
    path = repo.file_path("counter_dir") / "symbol_counter.py"
    if path not in _COUNTERS:
        spec = importlib.util.spec_from_file_location("symbol_counter", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _COUNTERS[path] = mod
    return _COUNTERS[path]


def pdf_has_text(path: Path) -> bool:
    from pypdf import PdfReader
    return any((p.extract_text() or "").strip() for p in PdfReader(str(path)).pages)


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(MB), b""):
            h.update(chunk)
    return h.hexdigest()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _safe_name(name: str) -> str:
    n = Path(str(name).replace("\\", "/")).name
    return re.sub(r"[^\w.\- ()]+", "_", n) or "file"


# ------------------------------------------------------------------ service

class Uc1aService:
    def __init__(self, db: Database, repo: DataRepository, state_dir: Path, limits: Limits | None = None,
                 converter: DrawingConverter | None = None):
        self.db, self.repo = db, repo
        self.upload_dir = Path(state_dir) / "uploads"
        self.report_dir = Path(state_dir) / "reports"
        self.limits = limits or parse_limits(repo.table("upload_limits"))
        self.converter = converter or NotConfiguredConverter()
        self.counter = load_counter(repo)
        self.started_at = _now()
        self.pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="uc1a")
        drawings = repo.file_path("drawings_dir")
        self.stand_in_hashes = {_sha256(p): p.name for p in drawings.iterdir() if p.suffix.lower() in (".dxf", ".pdf")}
        key = repo.table("answer_key_counts")
        self.answer_key = {(r.drawing_no, r.symbol): r for r in key.itertuples()}
        self.vision = None               # set by the app: PdfVision (AI reads PDF drawings; a person confirms)
        self._relocate_uploads()

    def _relocate_uploads(self) -> None:
        """Data brought from another machine keeps that machine's file paths: point them at this data folder's
        uploads (same batch/file folders) when the file is there."""
        for f in self.db.query("SELECT id, stored_path, dxf_path FROM uploaded_file"):
            new = {}
            for col in ("stored_path", "dxf_path"):
                p = (f[col] or "").replace("\\", "/")
                i = p.rfind("/uploads/")
                if i < 0 or Path(f[col]).exists():
                    continue
                cand = self.upload_dir / p[i + len("/uploads/"):]
                if cand.exists():
                    new[col] = str(cand)
            if new:
                with self.db._lock:
                    self.db.conn.execute(f"UPDATE uploaded_file SET {', '.join(k + ' = ?' for k in new)} WHERE id = ?",
                                         (*new.values(), f["id"]))
                    self.db.conn.commit()

    def busy_files(self) -> int:
        return self.db.query("SELECT COUNT(*) AS n FROM uploaded_file WHERE status IN ('queued', 'processing')")[0]["n"]

    def wait_idle(self, timeout_s: float) -> bool:
        """True once no drawing is queued or being processed (their files are open while they are read)."""
        import time
        end = time.monotonic() + timeout_s
        while self.busy_files():
            if time.monotonic() >= end:
                return False
            time.sleep(0.1)
        return True

    # ---------------- upload
    def create_batch(self, user: dict, items: list[tuple[str, BinaryIO]]) -> dict:
        lim = self.limits
        if not items:
            raise LimitError("No files in the upload.")
        sized = []
        for name, fh in items:
            fh.seek(0, 2)
            size = fh.tell()
            fh.seek(0)
            sized.append((_safe_name(name), size, fh))
        if len(sized) > lim.max_files_per_set:
            raise LimitError(f"Too many files: {len(sized)} in one upload. The limit is {lim.max_files_per_set} files "
                             f"per building set ({lim.source}).")
        total = sum(s for _, s, _ in sized)
        if total > lim.max_set_bytes:
            raise LimitError(f"The building set is {total / MB:.1f} MB; the limit is {lim.max_set_bytes / MB:g} MB per set "
                             f"in a single upload ({lim.source}). Split the set into two uploads.")

        decided = []
        for name, size, fh in sized:
            ext = Path(name).suffix.lower()
            if ext not in DRAWING_EXTS:
                decided.append((name, size, fh, "rejected", f"Unsupported file type {ext or '(none)'}: upload DXF, DWG or PDF."))
            elif size > lim.per_file_bytes[ext]:
                decided.append((name, size, fh, "rejected",
                                over_limit_message(size, lim.per_file_bytes[ext], ext, lim.source)))
            else:
                decided.append((name, size, fh, "queued", "Waiting to be processed"))
        accepted = sum(s for _, s, _, st, _ in decided if st == "queued")
        used = self.db.query("SELECT COALESCE(SUM(total_bytes), 0) AS n FROM upload_batch WHERE user_id = ? AND created_at >= ?",
                             (user["id"], self.started_at))[0]["n"]
        if used + accepted > lim.max_session_bytes:
            raise LimitError(f"Upload session limit reached: {used / MB:.1f} MB already uploaded in this session plus "
                             f"{accepted / MB:.1f} MB now exceeds {lim.max_session_bytes / MB:g} MB per session "
                             f"({lim.source}). Larger sets go in two sessions.")

        bid = uuid.uuid4().hex[:10]
        self.db.execute("INSERT INTO upload_batch (id, created_at, user_id, total_bytes) VALUES (?,?,?,?)",
                        (bid, _now(), user["id"], accepted))
        queued = []
        for seq, (name, size, fh, status, msg) in enumerate(decided):
            fid = uuid.uuid4().hex[:10]
            stored, sha, source_class = None, None, None
            if status == "queued":
                d = self.upload_dir / bid / fid
                d.mkdir(parents=True, exist_ok=True)
                stored = d / name
                with open(stored, "wb") as out:
                    shutil.copyfileobj(fh, out, MB)
                sha = _sha256(stored)
                source_class = "stand_in" if sha in self.stand_in_hashes else "uploaded"
                queued.append(fid)
            self.db.execute(
                "INSERT INTO uploaded_file (id, batch_id, seq, name, ext, size, sha256, stored_path, status, progress, message, source_class)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (fid, bid, seq, name, Path(name).suffix.lower(), size, sha, str(stored) if stored else None, status,
                 0 if status == "queued" else 100, msg, source_class))
        self.db.audit(user, "upload_batch", "upload_batch", bid,
                      dict(files=[d[0] for d in decided], accepted=len(queued), bytes=accepted))
        for fid in queued:
            self.pool.submit(self._process, fid)
        return self.batch_view(bid)

    def create_stand_in_batch(self, user: dict) -> dict:
        d = self.repo.file_path("drawings_dir")
        handles = [(p.name, open(p, "rb")) for p in (d / "SH-EL-LT-L07.dxf", d / "SH-EL-LT-B01.dxf")]
        try:
            return self.create_batch(user, handles)
        finally:
            for _, fh in handles:
                fh.close()

    # ---------------- background processing
    def _set(self, fid: str, **kv):
        cols = ", ".join(f"{k} = ?" for k in kv)
        self.db.execute(f"UPDATE uploaded_file SET {cols} WHERE id = ?", (*kv.values(), fid))

    def _process(self, fid: str):
        f = self.db.query("SELECT * FROM uploaded_file WHERE id = ?", (fid,))[0]
        path = Path(f["stored_path"])
        self._set(fid, status="processing", progress=10, message="Reading drawing")
        try:
            note = ""
            if f["ext"] == ".pdf" and self.vision is not None and self.vision.available() and self._pdf_vector(fid, f, path):
                return
            if f["ext"] == ".pdf" and self.vision is not None and self.vision.available():
                self._set(fid, progress=30, message="Reading the PDF drawing with AI vision")
                r = self.vision.read(path)
                desc = {x["code"]: x["description"] for x in r["legend"]}
                dno = r["drawing_no"] or Path(f["name"]).stem
                lvl = r["level"] or "(level not read)"
                rows = [dict(symbol=c["code"], description=desc.get(c["code"], ""), in_legend=True,
                             plan_inserts=c["count"], duplicates=0, count=c["count"],
                             flag=("AI read: " + c["note"]) if c["note"] else "AI read", drawing_no=dno, level=lvl)
                        for c in r["counts"]]
                self._set(fid, status="needs_review", progress=100, drawing_no=dno, level=lvl, legend_layer="AI vision",
                          result=json.dumps(rows), legend=json.dumps([dict(c, block=None) for c in r["legend"]]),
                          meta=json.dumps(dict(legend_found=bool(r["legend"]), legend_rows=len(r["legend"]),
                                               swatches_skipped=0, ai_read=True)),
                          message="Read by AI vision. Check the counts and confirm them; they are used only after that.")
                return
            if f["ext"] == ".pdf":
                text = pdf_has_text(path)
                msg = ("This PDF has no text layer (the drawing is vector lines or a scan), so its legend and symbols cannot be read. "
                       if not text else "PDF take-off is not supported in this demo. ")
                self._set(fid, status="unsupported", progress=100,
                          message=msg + "PDF take-off is not supported: upload the DXF, or the DWG through the conversion step.")
                return
            if f["ext"] == ".dwg":
                try:
                    out_dir = path.parent / "converted"
                    out_dir.mkdir(exist_ok=True)
                    dxf = Path(self.converter.convert(path, out_dir))
                except ConversionNotConfigured as e:
                    self._set(fid, status="needs_conversion", progress=100, message=str(e))
                    return
                note = f"Converted by {self.converter.name}. "
            else:
                dxf = path
            self._set(fid, progress=40, message="Counting symbols")
            results, _, meta = self.counter.count_drawing(str(dxf))
            import ezdxf  # local: only needed here
            _, rows, layer = self.counter.find_legend(ezdxf.readfile(str(dxf)).modelspace())
            legend = [dict(code=r["code"], description=r["description"], block=r["block"]) for r in rows]
            self._set(fid, status="done", progress=100, dxf_path=str(dxf), drawing_no=meta["drawing_no"], level=meta["level"],
                      result=json.dumps(results), legend=json.dumps(legend), legend_layer=layer,
                      meta=json.dumps(dict(legend_found=meta["legend_found"], legend_rows=meta["legend_rows"],
                                           swatches_skipped=meta["swatches_skipped"])),
                      message=note + ("Counted" if meta["legend_found"] else "Counted, but NO LEGEND FOUND on this drawing"))
        except Exception as e:  # noqa: BLE001 - reported to the user per file
            self._set(fid, status="failed", progress=100, message=f"Could not read this drawing: {type(e).__name__}: {e}")

    def _pdf_vector(self, fid: str, f: dict, path: Path) -> bool:
        """A CAD-made PDF: symbols counted exactly from its lines (pdf_vector); AI reads only the legend's words.
        False when the PDF has no legend grid or the rows do not line up (then the AI reading, checked by a person)."""
        from . import pdf_vector
        self._set(fid, progress=20, message="Finding the legend in the PDF drawing")
        leg = pdf_vector.find_legend(path)
        if not leg:
            return False
        self._set(fid, progress=40, message="Reading the legend words")
        words = self.vision.read_legend(path, pdf_vector.legend_png(path, leg["box"]), leg["rows"])
        codes = [x["code"] for x in words["legend"]]
        self._set(fid, progress=70, message="Counting symbols from the drawing's lines")
        res = pdf_vector.count(path, codes)
        if not res:
            return False
        desc = {x["code"]: x["description"] for x in words["legend"]}
        dno = words["drawing_no"] or Path(f["name"]).stem
        lvl = words["level"] or "(level not read)"
        rows = []
        for c in codes:
            n, d = res["counts"][c], res["duplicates"][c]
            flag = (f"{d} stacked duplicate(s) to ignore" if d else "") or ("In legend, not used on this level" if n == 0 else "")
            rows.append(dict(symbol=c, description=desc.get(c, ""), in_legend=True, plan_inserts=n + d, duplicates=d,
                             count=n, flag=flag, drawing_no=dno, level=lvl))
        self._set(fid, status="done", progress=100, dxf_path=str(path), drawing_no=dno, level=lvl,
                  legend_layer="PDF legend table", result=json.dumps(rows),
                  legend=json.dumps([dict(x, block=None) for x in words["legend"]]),
                  meta=json.dumps(dict(legend_found=True, legend_rows=len(codes), swatches_skipped=0, pdf_vector=True,
                                       places=res["places"])),
                  message="PDF: symbols counted from the drawing's lines; legend words read by AI")
        return True

    # ---------------- views
    def _batch(self, bid: str) -> dict:
        b = self.db.query("SELECT * FROM upload_batch WHERE id = ?", (bid,))
        if not b:
            raise KeyError(bid)
        return b[0]

    def _files(self, bid: str) -> list[dict]:
        return self.db.query("SELECT * FROM uploaded_file WHERE batch_id = ? ORDER BY seq", (bid,))

    def _all_rows(self, files: list[dict]) -> list[dict]:
        rows = []
        for f in files:
            if f["status"] == "done":
                for r in json.loads(f["result"]):
                    rows.append(dict(r, file_id=f["id"], seq=f["seq"], source_class=f["source_class"]))
        return rows

    def confirm_ai_counts(self, user: dict, bid: str, fid: str, body: dict) -> dict:
        """A person checks the AI-read counts of a PDF drawing (and may correct them); only then are they used."""
        f = next((x for x in self._files(bid) if x["id"] == fid), None)
        if f is None:
            raise KeyError(fid)
        if f["status"] != "needs_review":
            raise ValueError(f"This drawing is {f['status']}, not waiting for a check.")
        counts = {str(k): int(v) for k, v in (body.get("counts") or {}).items()}
        if any(v < 0 for v in counts.values()):
            raise ValueError("Counts cannot be negative.")
        dno = (body.get("drawing_no") or f["drawing_no"] or "").strip()
        lvl = (body.get("level") or f["level"] or "").strip()
        rows = json.loads(f["result"] or "[]")
        for r in rows:
            n = counts.get(r["symbol"], r["count"])
            r.update(count=n, plan_inserts=n, drawing_no=dno, level=lvl,
                     flag=f"AI read, checked by {user.get('name') or user['id']}")
        self._set(fid, status="done", result=json.dumps(rows), drawing_no=dno, level=lvl,
                  message="Read by AI vision; counts checked and confirmed")
        self.db.audit(user, "confirm_ai_counts", "uploaded_file", fid, dict(batch=bid, counts=counts))
        return self.batch_view(bid)

    def symbols(self, bid: str) -> list[str]:
        return sorted({r["symbol"] for r in self._all_rows(self._files(bid))})

    def batch_view(self, bid: str) -> dict:
        b = self._batch(bid)
        files = self._files(bid)
        rows = self._all_rows(files)
        selection = json.loads(b["selection"]) if b["selection"] else None

        sym: dict[str, dict] = {}
        for r in rows:
            s = sym.setdefault(r["symbol"], dict(symbol=r["symbol"], description=r["description"], in_legend_on=[],
                                                  not_in_legend_on=[]))
            (s["in_legend_on"] if r["in_legend"] else s["not_in_legend_on"]).append(r["drawing_no"])
            if r["in_legend"]:
                s["description"] = r["description"]
        selected = set(selection) if selection is not None else set(sym)
        for s in sym.values():
            s["selected"] = s["symbol"] in selected

        per_level = []
        for r in sorted((r for r in rows if r["symbol"] in selected), key=lambda r: (r["seq"], r["symbol"])):
            match = None
            if r["source_class"] == "stand_in":
                k = self.answer_key.get((r["drawing_no"], r["symbol"]))
                match = bool(k is not None and (k.level, k.block_inserts_on_plan, k.duplicate_inserts, k.true_count, bool(k.in_legend))
                             == (r["level"], r["plan_inserts"], r["duplicates"], r["count"], r["in_legend"]))
            per_level.append({k: r[k] for k in ("file_id", "drawing_no", "level", "symbol", "description", "in_legend",
                                                 "plan_inserts", "duplicates", "count", "flag")} | dict(answer_key_match=match))

        levels = [dict(file_id=f["id"], drawing_no=f["drawing_no"], level=f["level"]) for f in files if f["status"] == "done"]
        totals = []
        for s in sorted(selected):
            if s not in sym:
                continue
            per = {r["drawing_no"]: r["count"] for r in per_level if r["symbol"] == s}
            totals.append(dict(symbol=s, description=sym[s]["description"], per_drawing=per, total=sum(per.values()),
                               flags=[f"{r['level']}: {r['flag']}" for r in per_level if r["symbol"] == s and r["flag"]]))

        fviews = []
        for f in files:
            meta = json.loads(f["meta"]) if f["meta"] else {}
            meta.pop("places", None)
            fviews.append(dict(id=f["id"], name=f["name"], size_mb=round(f["size"] / MB, 3), status=f["status"],
                               progress=f["progress"], message=f["message"], source_class=f["source_class"],
                               drawing_no=f["drawing_no"], level=f["level"], legend_layer=f["legend_layer"],
                               legend=json.loads(f["legend"]) if f["legend"] else [], **meta,
                               ai_counts=([dict(symbol=r["symbol"], description=r["description"], count=r["count"],
                                                note=r["flag"]) for r in json.loads(f["result"] or "[]")]
                                          if f["status"] == "needs_review" else None)))
        return dict(id=bid, created_at=b["created_at"], user_id=b["user_id"], files=fviews,
                    processing=any(f["status"] not in TERMINAL for f in files),
                    symbols=sorted(sym.values(), key=lambda s: s["symbol"]), selection=selection,
                    levels=levels, per_level=per_level, building_totals=totals)

    def list_batches(self) -> list[dict]:
        out = []
        for b in self.db.query("SELECT * FROM upload_batch ORDER BY created_at DESC, rowid DESC"):
            fs = self._files(b["id"])
            out.append(dict(id=b["id"], created_at=b["created_at"], user_id=b["user_id"], files=[f["name"] for f in fs],
                            done=sum(f["status"] == "done" for f in fs)))
        return out

    def set_selection(self, user: dict, bid: str, symbols: list[str]) -> dict:
        known = set(self.symbols(bid))
        unknown = sorted(set(symbols) - known)
        if unknown:
            raise ValueError(f"Not found on these drawings: {', '.join(unknown)}")
        self.db.execute("UPDATE upload_batch SET selection = ? WHERE id = ?", (json.dumps(sorted(set(symbols))), bid))
        self.db.audit(user, "select_symbols", "upload_batch", bid, dict(symbols=sorted(set(symbols))))
        return self.batch_view(bid)

    def report(self, user: dict, bid: str) -> Path:
        view = self.batch_view(bid)
        selected = [s["symbol"] for s in view["symbols"] if s["selected"]]
        if not selected:
            raise ValueError("Select at least one symbol to report.")
        paths = [f["dxf_path"] for f in self._files(bid) if f["status"] == "done"]
        self.report_dir.mkdir(parents=True, exist_ok=True)
        out = self.report_dir / f"UC1A_counts_{bid}_{uuid.uuid4().hex[:6]}.xlsx"
        self.counter.build_report(paths, selected, str(out))
        from .xlsx_values import replace_sum_formulas
        replaced = replace_sum_formulas(out)        # BUILDING TOTAL as a number, not =SUM (decision 15)
        self.db.audit(user, "export_count_report", "upload_batch", bid,
                      dict(symbols=selected, drawings=len(paths), formulas_replaced=replaced))
        return out

    def file_dxf(self, bid: str, fid: str) -> str:
        f = self.db.query("SELECT * FROM uploaded_file WHERE id = ? AND batch_id = ?", (fid, bid))
        if not f or f[0]["status"] != "done":
            raise KeyError(fid)
        return f[0]["dxf_path"]


# ------------------------------------------------------------------ routes

class SelectionIn(BaseModel):
    symbols: list[str]


def router(service: Uc1aService, current_user):
    from .uc1a_svg import render_svg

    r = APIRouter(prefix="/api/uc1a")

    def _get(bid):
        try:
            return service.batch_view(bid)
        except KeyError:
            raise HTTPException(404, f"No upload batch {bid}")

    @r.get("/limits")
    def limits():
        return service.limits.as_dict() | dict(converter=service.converter.name)

    @r.get("/batches")
    def batches():
        return service.list_batches()

    @r.post("/batches")
    def upload(files: list[UploadFile] = File(...), user: dict = Depends(current_user)):
        try:
            return service.create_batch(user, [(f.filename or "file", f.file) for f in files])
        except LimitError as e:
            raise HTTPException(413, str(e))

    @r.post("/batches/stand-in")
    def stand_in(user: dict = Depends(current_user)):
        try:
            return service.create_stand_in_batch(user)
        except LimitError as e:
            raise HTTPException(413, str(e))

    @r.get("/batches/{bid}")
    def batch(bid: str):
        return _get(bid)

    @r.put("/batches/{bid}/selection")
    def selection(bid: str, body: SelectionIn, user: dict = Depends(current_user)):
        _get(bid)
        try:
            return service.set_selection(user, bid, body.symbols)
        except ValueError as e:
            raise HTTPException(422, str(e))

    @r.post("/batches/{bid}/files/{fid}/confirm")
    def confirm(bid: str, fid: str, body: dict, user: dict = Depends(current_user)):
        try:
            return service.confirm_ai_counts(user, bid, fid, body)
        except KeyError:
            raise HTTPException(404, "Unknown drawing")
        except ValueError as e:
            raise HTTPException(409, str(e))

    @r.get("/batches/{bid}/report.xlsx")
    def report(bid: str, user: dict = Depends(current_user)):
        _get(bid)
        try:
            p = service.report(user, bid)
        except ValueError as e:
            raise HTTPException(422, str(e))
        return FileResponse(p, filename=f"UC1A_symbol_counts_{bid}.xlsx",
                            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

    @r.get("/batches/{bid}/files/{fid}/view.svg")
    def view(bid: str, fid: str, symbols: str = ""):
        try:
            path = service.file_dxf(bid, fid)
        except KeyError:
            raise HTTPException(404, "No counted drawing with that id")
        wanted = [s for s in symbols.split(",") if s]
        if path.lower().endswith(".pdf"):
            from . import pdf_vector
            places = json.loads(service.db.query("SELECT meta FROM uploaded_file WHERE id = ?", (fid,))[0]["meta"])["places"]
            return Response(pdf_vector.render_svg(Path(path), places, wanted), media_type="image/svg+xml")
        return Response(render_svg(service.counter, path, wanted), media_type="image/svg+xml")

    return r
