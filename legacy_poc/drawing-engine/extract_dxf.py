"""Read-only DXF inventory extractor. It does not classify Beta devices.
Requires Python 3.10+ and ezdxf. Output is deterministic JSON for review.
"""
from __future__ import annotations
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

EXTRACTOR_VERSION = "0.3.0"


def _point(value: Any) -> list[float] | None:
    if value is None:
        return None
    try:
        return [round(float(value[0]), 6), round(float(value[1]), 6), round(float(value[2]), 6)]
    except (TypeError, ValueError, IndexError):
        return None


def _load_mapping(mapping_path: Path | None) -> list[dict[str, Any]]:
    if mapping_path is None:
        return []
    payload = json.loads(mapping_path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or not isinstance(payload.get("rules", []), list):
        raise ValueError("CAD mapping JSON must contain a rules array")
    rules = payload.get("rules", [])
    for index, rule in enumerate(rules):
        if not isinstance(rule, dict) or not rule.get("block_name") or not rule.get("symbol_key") or not rule.get("description"):
            raise ValueError(f"CAD mapping rule {index + 1} requires block_name, symbol_key and description")
    return rules


def extract(source: Path, mapping_path: Path | None = None) -> dict[str, Any]:
    try:
        import ezdxf
    except ImportError as exc:
        raise RuntimeError("Missing dependency. Install with: pip install ezdxf") from exc

    rules = _load_mapping(mapping_path)
    doc = ezdxf.readfile(source)
    modelspace = doc.modelspace()
    entities: list[dict[str, Any]] = []
    entity_counts: Counter[str] = Counter()
    layer_counts: Counter[str] = Counter()
    block_counts: Counter[str] = Counter()

    for entity in modelspace:
        kind = entity.dxftype()
        layer = str(entity.dxf.get("layer", "0"))
        record: dict[str, Any] = {
            "handle": str(entity.dxf.get("handle", "")),
            "type": kind,
            "layer": layer,
        }
        entity_counts[kind] += 1
        layer_counts[layer] += 1

        if kind == "INSERT":
            block = str(entity.dxf.name)
            block_counts[block] += 1
            record.update({
                "block_name": block,
                "insert": _point(entity.dxf.insert),
                "rotation": round(float(entity.dxf.get("rotation", 0)), 6),
                "scale": [round(float(entity.dxf.get(axis, 1)), 6) for axis in ("xscale", "yscale", "zscale")],
            })
            matched = next((rule for rule in rules
                            if str(rule["block_name"]).casefold() == block.casefold()
                            and (not rule.get("layer") or str(rule["layer"]).casefold() == layer.casefold())), None)
            if matched:
                record.update({
                    "symbol_key": matched["symbol_key"],
                    "mapped_description": matched["description"],
                    "classification_status": "REVIEW_REQUIRED",
                    "quantity_candidate": 1,
                    "mapping_rule_ref": matched.get("rule_ref", "LOCAL_CONFIG"),
                })
        elif kind == "TEXT":
            record["text"] = str(entity.dxf.text)
            record["insert"] = _point(entity.dxf.insert)
            record["height"] = round(float(entity.dxf.get("height", 0)), 6)
        elif kind == "MTEXT":
            record["text"] = str(entity.text)
            record["insert"] = _point(entity.dxf.insert)
            record["char_height"] = round(float(entity.dxf.get("char_height", 0)), 6)
        elif kind == "LINE":
            record.update({"start": _point(entity.dxf.start), "end": _point(entity.dxf.end)})
        elif kind in {"CIRCLE", "ARC"}:
            record.update({"center": _point(entity.dxf.center), "radius": round(float(entity.dxf.radius), 6)})
            if kind == "ARC":
                record.update({"start_angle": round(float(entity.dxf.start_angle), 6), "end_angle": round(float(entity.dxf.end_angle), 6)})
        elif kind in {"LWPOLYLINE", "POLYLINE"}:
            try:
                record["vertices"] = [_point(vertex[:3]) for vertex in entity.get_points("xyz")]
            except (AttributeError, TypeError, ValueError):
                record["vertices"] = []
        entities.append(record)

    mapped_inserts = [entity for entity in entities if entity.get("classification_status") == "REVIEW_REQUIRED"]
    symbol_suggestions: dict[str, dict[str, Any]] = {}
    for entity in mapped_inserts:
        key = str(entity["symbol_key"])
        suggestion = symbol_suggestions.setdefault(key, {
            "symbol_key": key,
            "description": entity["mapped_description"],
            "quantity_candidate": 0,
            "status": "REVIEW_REQUIRED",
            "source_handles": [],
        })
        suggestion["quantity_candidate"] += 1
        suggestion["source_handles"].append(entity["handle"])

    return {
        "extractor_version": EXTRACTOR_VERSION,
        "file": source.name,
        "modelspace_entity_count": len(entities),
        "entity_counts": dict(sorted(entity_counts.items())),
        "layer_counts": dict(sorted(layer_counts.items())),
        "block_insert_counts": dict(sorted(block_counts.items())),
        "entities": entities,
        "symbol_suggestions": list(symbol_suggestions.values()),
        "classification_status": "REVIEW_REQUIRED" if mapped_inserts else "NOT_CLASSIFIED",
        "mapping_rules_loaded": len(rules),
        "review_note": "Exact local block/layer mapping suggestions are provisional and remain REVIEW_REQUIRED. Confirm the mapping against Beta's drawing legend and approve quantities in the engineering workflow.",
    }


def main() -> int:
    if len(sys.argv) not in {2, 3}:
        print("Usage: python extract_dxf.py drawing.dxf [mapping.json]", file=sys.stderr)
        return 2
    source = Path(sys.argv[1]).resolve()
    mapping = Path(sys.argv[2]).resolve() if len(sys.argv) == 3 else None
    if not source.is_file() or source.suffix.lower() != ".dxf":
        print("Input must be an existing .dxf file", file=sys.stderr)
        return 2
    try:
        print(json.dumps(extract(source, mapping), ensure_ascii=False, separators=(",", ":")))
        return 0
    except Exception as exc:  # surfaced to API as a controlled extraction failure
        print(f"DXF extraction failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
