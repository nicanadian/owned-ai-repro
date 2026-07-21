"""Standalone durable write-back, derived-index rebuild, and replay demo."""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from pathlib import Path
from typing import Any

from .contracts import canonical_sha256, validate_canonical_scenario, validate_condition_packet, validate_semantic_response


def _append(path: Path, event: dict[str, Any], previous: str | None) -> dict[str, Any]:
    core = {**event, "previous_record_hash": previous}
    row = {**core, "record_hash": canonical_sha256(core)}
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n")
        handle.flush()
        os.fsync(handle.fileno())
    return row


def _read_chain(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    previous = None
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        row = json.loads(line)
        claimed = row.pop("record_hash")
        if row.get("previous_record_hash") != previous or canonical_sha256(row) != claimed:
            raise ValueError(f"audit_chain_invalid:line_{number}")
        row["record_hash"] = claimed
        rows.append(row)
        previous = claimed
    return rows


def _rebuild_index(db_path: Path, rows: list[dict[str, Any]]) -> int:
    if db_path.exists():
        db_path.unlink()
    with sqlite3.connect(db_path) as db:
        db.execute("create table events(sequence integer primary key, event_type text not null, record_hash text not null, payload text not null)")
        for row in rows:
            db.execute("insert into events values (?, ?, ?, ?)", (row["sequence"], row["event_type"], row["record_hash"], json.dumps(row["payload"], sort_keys=True)))
        db.commit()
        count = db.execute("select count(*) from events").fetchone()[0]
    return int(count)


def writeback_and_replay(root: Path | str, scenario_value: dict[str, Any], packet_value: dict[str, Any], response_value: dict[str, Any], score_value: dict[str, Any]) -> dict[str, Any]:
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    if any(root.iterdir()):
        raise ValueError("audit_root_not_empty")
    scenario = validate_canonical_scenario(scenario_value)
    packet = validate_condition_packet(packet_value)
    response = validate_semantic_response(response_value)
    if score_value.get("verdict") != "pass":
        raise ValueError("score_not_pass")
    ledger = root / "events.jsonl"
    payloads = [
        ("scenario_registered", {"scenario_id": scenario["scenario_id"], "scenario_hash": canonical_sha256(scenario)}),
        ("packet_accepted", {"packet_id": packet["packet_id"], "packet_hash": canonical_sha256(packet)}),
        ("continuation_validated", {"response_hash": canonical_sha256(response), "score_hash": canonical_sha256(score_value)}),
        ("continuation_committed", {"canonical_artifact_id": response["reconstruction"]["canonical_artifact_id"], "next_step": response["continuation"]["next_step"], "execution_allowed": response["continuation"]["execution_allowed"]}),
    ]
    previous = None
    for sequence, (event_type, payload) in enumerate(payloads, 1):
        previous = _append(ledger, {"schema_version": "owned_ai.reference_event.v1", "sequence": sequence, "event_type": event_type, "payload": payload}, previous)["record_hash"]
    rows = _read_chain(ledger)
    rebuilt = _rebuild_index(root / "derived-index.sqlite", rows)
    replay_payload = rows[-1]["payload"]
    receipt = {
        "schema_version": "owned_ai.reference_replay_receipt.v1",
        "ledger_hash": "sha256:" + hashlib.sha256(ledger.read_bytes()).hexdigest(),
        "record_count": len(rows),
        "chain_verified": True,
        "index_rebuilt": rebuilt == len(rows),
        "replay": {**replay_payload, "real_world_action_executed": False},
    }
    (root / "receipt.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return {"durable_acknowledgements": len(rows), "restart_sequence": len(rows), "chain_verified": True, "index_rebuilt": rebuilt == len(rows), "rebuild_records": rebuilt, "receipt_export_count": 1, "replay": receipt["replay"]}
