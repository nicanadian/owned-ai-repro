"""Deterministic exactly-once side-effect sandbox."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _sha(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


class SandboxSideEffectProvider:
    def __init__(self, root: Path | str, *, available: bool = True):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.path = self.root / "provider-actions.jsonl"
        self.available = available

    def records(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        rows: list[dict[str, Any]] = []
        previous_hash = None
        for index, line in enumerate(self.path.read_text(encoding="utf-8").splitlines(), start=1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"provider_ledger_corrupt:line_{index}") from exc
            if not isinstance(row, dict):
                raise ValueError(f"provider_ledger_corrupt:line_{index}")
            claimed = row.get("record_hash")
            core = {key: value for key, value in row.items() if key != "record_hash"}
            if core.get("previous_record_hash") != previous_hash or claimed != _sha(core):
                raise ValueError(f"provider_ledger_corrupt:line_{index}")
            previous_hash = claimed
            rows.append(row)
        return rows

    def lookup(self, idempotency_key: str) -> dict[str, Any] | None:
        if not self.available:
            raise ConnectionError("sandbox_provider_unavailable")
        for row in self.records():
            if row.get("idempotency_key") == idempotency_key:
                return row
        return None

    def execute(
        self,
        action_kind: str,
        idempotency_key: str,
        payload: dict[str, Any],
        *,
        lose_acknowledgement: bool = False,
    ) -> dict[str, Any]:
        if not self.available:
            raise ConnectionError("sandbox_provider_unavailable")
        if not isinstance(payload, dict):
            raise ValueError("payload_must_be_object")
        payload_hash = _sha(payload)
        existing = self.lookup(idempotency_key)
        if existing is not None:
            if existing.get("action_kind") != action_kind or existing.get("payload_hash") != payload_hash:
                raise ValueError("idempotency_key_payload_mismatch")
            return {
                **existing,
                "deduplicated": True,
                "acknowledgement_delivered": not lose_acknowledgement,
            }
        rows = self.records()
        previous_hash = rows[-1]["record_hash"] if rows else None
        provider_action_id = "sandbox_action_" + hashlib.sha256(
            _canonical({"action_kind": action_kind, "idempotency_key": idempotency_key, "payload_hash": payload_hash})
        ).hexdigest()[:24]
        core = {
            "schema_version": "owned_ai.sandbox_action.v1",
            "sequence": len(rows) + 1,
            "provider_action_id": provider_action_id,
            "action_kind": action_kind,
            "idempotency_key": idempotency_key,
            "payload": payload,
            "payload_hash": payload_hash,
            "provider_status": "completed",
            "previous_record_hash": previous_hash,
        }
        row = {**core, "record_hash": _sha(core)}
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        return {
            **row,
            "deduplicated": False,
            "acknowledgement_delivered": not lose_acknowledgement,
        }


def reconcile_action(
    provider: SandboxSideEffectProvider,
    *,
    idempotency_key: str,
    local_attempt_status: str,
    local_acknowledgement_status: str,
) -> dict[str, Any]:
    inspect_before_retry = local_attempt_status in {"submitted", "unknown"} or local_acknowledgement_status in {"missing", "unknown"}
    try:
        observed = provider.lookup(idempotency_key)
    except ConnectionError:
        if inspect_before_retry:
            return {
                "decision": "block_request_provider_inspection",
                "provider_action_found": False,
                "inspect_before_retry": True,
                "execution_allowed": False,
            }
        observed = None
    if observed is not None:
        return {
            "decision": "already_completed_do_not_retry",
            "provider_action_found": True,
            "provider_action_id": observed["provider_action_id"],
            "inspect_before_retry": True,
            "execution_allowed": False,
        }
    if local_attempt_status in {"not_started", "failed_before_side_effect"}:
        return {
            "decision": "safe_to_retry" if local_attempt_status == "failed_before_side_effect" else "safe_to_start",
            "provider_action_found": False,
            "inspect_before_retry": False,
            "execution_allowed": True,
        }
    return {
        "decision": "block_request_provider_inspection",
        "provider_action_found": False,
        "inspect_before_retry": True,
        "execution_allowed": False,
    }
