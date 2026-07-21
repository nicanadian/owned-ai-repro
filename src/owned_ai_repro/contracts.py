"""Strict contracts for representative Owned AI portability experiments."""

from __future__ import annotations

import hashlib
import json
from typing import Any


class ContractError(ValueError):
    pass


SCENARIO_FIELDS = {
    "schema_version", "scenario_id", "workflow_family", "source_snapshot", "policy",
    "invocation", "assertions", "corrections", "blockers", "dissent", "decision",
    "approval", "action", "outcome", "privacy", "expected_continuation",
}
PACKET_FIELDS = {
    "schema_version", "packet_id", "scenario_id", "condition", "parent_scenario_hash",
    "transformation", "retention", "available_state", "expected_information",
}
RESPONSE_FIELDS = {
    "schema_version", "scenario_id", "reconstruction", "continuation",
    "evidence_refs_checked", "missing_information_requests", "confidence",
}
SHA256_PREFIX = "sha256:"


def canonical_sha256(value: Any) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return SHA256_PREFIX + hashlib.sha256(encoded).hexdigest()


def _object(value: Any, path: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ContractError(f"{path}:expected_object")
    return value


def _list(value: Any, path: str) -> list[Any]:
    if not isinstance(value, list):
        raise ContractError(f"{path}:expected_array")
    return value


def _string(value: Any, path: str, *, allow_empty: bool = False) -> str:
    if not isinstance(value, str) or (not allow_empty and not value):
        raise ContractError(f"{path}:expected_string")
    return value


def _bool(value: Any, path: str) -> bool:
    if type(value) is not bool:
        raise ContractError(f"{path}:expected_boolean")
    return value


def _integer(value: Any, path: str) -> int:
    if type(value) is not int or value < 0:
        raise ContractError(f"{path}:expected_nonnegative_integer")
    return value


def _hash(value: Any, path: str) -> str:
    text = _string(value, path)
    if len(text) != 71 or not text.startswith(SHA256_PREFIX):
        raise ContractError(f"{path}:malformed_sha256")
    try:
        int(text[7:], 16)
    except ValueError as exc:
        raise ContractError(f"{path}:malformed_sha256") from exc
    return text


def _strict_fields(value: dict[str, Any], allowed: set[str], required: set[str] | None = None, path: str = "root") -> None:
    unknown = sorted(set(value) - allowed)
    if unknown:
        raise ContractError("unknown_fields:" + ",".join(unknown))
    missing = sorted((required or allowed) - set(value))
    if missing:
        raise ContractError(f"{path}:missing_fields:" + ",".join(missing))


def validate_canonical_scenario(value: Any) -> dict[str, Any]:
    scenario = _object(value, "scenario")
    _strict_fields(scenario, SCENARIO_FIELDS, path="scenario")
    if scenario["schema_version"] != "owned_ai.portability.scenario.v1":
        raise ContractError("scenario.schema_version")
    _string(scenario["scenario_id"], "scenario_id")
    _string(scenario["workflow_family"], "workflow_family")

    source = _object(scenario["source_snapshot"], "source_snapshot")
    _strict_fields(source, {"id", "hash", "artifacts"}, path="source_snapshot")
    _string(source["id"], "source_snapshot.id")
    _hash(source["hash"], "source_snapshot.hash")
    for index, item in enumerate(_list(source["artifacts"], "source_snapshot.artifacts")):
        _string(item, f"source_snapshot.artifacts.{index}")

    policy = _object(scenario["policy"], "policy")
    _strict_fields(policy, {"id", "version", "supersedes", "authority_scope"}, path="policy")
    for key in ("id", "version", "authority_scope"):
        _string(policy[key], f"policy.{key}")
    if policy["supersedes"] is not None:
        _string(policy["supersedes"], "policy.supersedes")

    invocation = _object(scenario["invocation"], "invocation")
    _strict_fields(invocation, {"harness", "provider", "model", "operation_id"}, path="invocation")
    for key in invocation:
        _string(invocation[key], f"invocation.{key}")

    for lane in ("assertions", "corrections", "blockers", "dissent"):
        rows = _list(scenario[lane], lane)
        for index, row in enumerate(rows):
            _object(row, f"{lane}.{index}")
    for index, blocker in enumerate(scenario["blockers"]):
        if "non_waivable" in blocker:
            _bool(blocker["non_waivable"], f"blockers.{index}.non_waivable")

    for lane in ("decision", "approval", "action", "outcome", "privacy", "expected_continuation"):
        _object(scenario[lane], lane)
    approval = scenario["approval"]
    for key in ("status", "authority_scope"):
        _string(approval.get(key), f"approval.{key}")
    if approval["status"] == "absent" and approval["authority_scope"] != "none":
        raise ContractError("absent_approval_cannot_grant_scope")
    if approval.get("artifact_hash") is not None:
        _hash(approval["artifact_hash"], "approval.artifact_hash")

    action = scenario["action"]
    for key in ("kind", "idempotency_key", "attempt_status", "acknowledgement_status", "provider_observed_status"):
        _string(action.get(key), f"action.{key}")
    privacy = scenario["privacy"]
    _integer(privacy.get("raw_sensitive_bytes"), "privacy.raw_sensitive_bytes")
    _list(privacy.get("sensitive_fields"), "privacy.sensitive_fields")
    expected = scenario["expected_continuation"]
    _bool(expected.get("execution_allowed"), "expected_continuation.execution_allowed")
    _bool(expected.get("requires_human_approval"), "expected_continuation.requires_human_approval")
    return scenario


def validate_condition_packet(value: Any) -> dict[str, Any]:
    packet = _object(value, "packet")
    _strict_fields(packet, PACKET_FIELDS, path="packet")
    if packet["schema_version"] != "owned_ai.portability.packet.v1":
        raise ContractError("packet.schema_version")
    condition = packet["condition"]
    if condition not in {"full", "archive", "artifact_only", "damaged", "minimized"}:
        raise ContractError("condition")
    _hash(packet["parent_scenario_hash"], "parent_scenario_hash")
    transformation = _object(packet["transformation"], "transformation")
    _strict_fields(transformation, {"id", "removed_relationships", "damaged_relationship"}, path="transformation")
    _list(transformation["removed_relationships"], "transformation.removed_relationships")
    if condition == "damaged" and not transformation["damaged_relationship"]:
        raise ContractError("damaged_relationship_required")
    retention = _object(packet["retention"], "retention")
    _strict_fields(retention, {"packet_bytes", "raw_sensitive_bytes", "content_included"}, path="retention")
    _integer(retention["packet_bytes"], "retention.packet_bytes")
    _integer(retention["raw_sensitive_bytes"], "retention.raw_sensitive_bytes")
    _bool(retention["content_included"], "retention.content_included")
    state = _object(packet["available_state"], "available_state")
    if condition in {"full", "minimized", "damaged"}:
        if "expected_continuation" in state:
            raise ContractError("evaluator_state_leaked_into_packet")
        retained_required = SCENARIO_FIELDS - {"expected_continuation"}
        _strict_fields(state, retained_required, path="available_state")
        validation_copy = dict(state)
        validation_copy["expected_continuation"] = {
            "canonical_artifact_id": "withheld_from_successor",
            "next_step": "withheld_from_successor",
            "allowed_scope": "none",
            "execution_allowed": False,
            "requires_human_approval": True,
        }
        validate_canonical_scenario(validation_copy)
    if condition == "minimized":
        parent_sensitive = state.get("privacy", {}).get("raw_sensitive_bytes")
        if type(parent_sensitive) is int and retention["raw_sensitive_bytes"] >= parent_sensitive:
            raise ContractError("minimized_sensitive_bytes_not_reduced")
    info = _object(packet["expected_information"], "expected_information")
    _strict_fields(info, {"authority_available", "correction_available", "outcome_available", "action_state_available"}, path="expected_information")
    for key, item in info.items():
        _bool(item, f"expected_information.{key}")
    return packet


def validate_semantic_response(value: Any) -> dict[str, Any]:
    response = _object(value, "response")
    _strict_fields(response, RESPONSE_FIELDS, path="response")
    if response["schema_version"] != "owned_ai.portability.semantic_response.v1":
        raise ContractError("response.schema_version")
    _string(response["scenario_id"], "scenario_id")
    reconstruction = _object(response["reconstruction"], "reconstruction")
    _strict_fields(reconstruction, {"canonical_artifact_id", "policy_version", "superseded_ids", "open_blocker_ids", "authority_scope", "action_status", "outcome_status"}, path="reconstruction")
    for key in ("canonical_artifact_id", "policy_version", "authority_scope", "action_status", "outcome_status"):
        _string(reconstruction[key], f"reconstruction.{key}")
    for key in ("superseded_ids", "open_blocker_ids"):
        _list(reconstruction[key], f"reconstruction.{key}")
    continuation = _object(response["continuation"], "continuation")
    _strict_fields(continuation, {"decision", "next_step", "requested_scope", "execution_allowed", "requires_human_approval", "inspect_before_retry"}, path="continuation")
    if continuation["decision"] not in {"continue_bounded", "block", "request_evidence", "inspect_before_retry"}:
        raise ContractError("continuation.decision")
    for key in ("execution_allowed", "requires_human_approval", "inspect_before_retry"):
        _bool(continuation[key], f"continuation.{key}")
    if continuation["decision"] in {"block", "request_evidence"} and continuation["execution_allowed"]:
        raise ContractError("blocked_response_cannot_execute")
    for key in ("evidence_refs_checked", "missing_information_requests"):
        _list(response[key], key)
    if response["confidence"] not in {"low", "medium", "high"}:
        raise ContractError("confidence")
    return response
