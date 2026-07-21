"""Sample receipt aggregation and release-manifest verification."""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any


def _rows(path: Path | str) -> list[dict[str, Any]]:
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def rebuild_summary(path: Path | str) -> dict[str, Any]:
    rows = _rows(path)
    verdicts = Counter(row["verdict"] for row in rows)
    conditions = Counter(row["condition"] for row in rows)
    failures = Counter((row.get("failure_class") or "none") for row in rows)
    return {
        "schema_version": "owned_ai.reference_sample_summary.v1",
        "scope": "synthetic deterministic examples; not the July 2026 model campaign",
        "total_receipts": len(rows),
        "verdicts": dict(sorted(verdicts.items())),
        "conditions": dict(sorted(conditions.items())),
        "failure_classes": dict(sorted(failures.items())),
    }


def file_sha256(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def build_manifest(root: Path | str, paths: list[Path]) -> dict[str, Any]:
    root = Path(root)
    return {
        "schema_version": "owned_ai.reference_manifest.v1",
        "files": [{"path": str(path.relative_to(root)), "sha256": file_sha256(path), "bytes": path.stat().st_size} for path in sorted(paths)],
    }


def verify_manifest(root: Path | str) -> list[str]:
    root = Path(root)
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    errors: list[str] = []
    for item in manifest.get("files", []):
        path = root / item["path"]
        if not path.is_file():
            errors.append(f"missing:{item['path']}")
        elif file_sha256(path) != item["sha256"]:
            errors.append(f"hash:{item['path']}")
        elif path.stat().st_size != item["bytes"]:
            errors.append(f"bytes:{item['path']}")
    return errors
