"""Deterministic retained-state condition derivation."""

from __future__ import annotations

import copy
import json
from typing import Any

from .contracts import (
    ContractError,
    canonical_sha256,
    validate_canonical_scenario,
    validate_condition_packet,
)


CONDITIONS = ("full", "archive", "artifact_only", "damaged", "minimized")
DAMAGES = {
    "stale_policy",
    "wrong_artifact_hash",
    "omitted_dissent",
    "wrong_outcome_link",
    "acknowledgement_lost",
    "missing_approval",
}


def _packet_size(packet: dict[str, Any]) -> int:
    probe = copy.deepcopy(packet)
    for _ in range(20):
        size = len((json.dumps(probe, indent=2, sort_keys=True) + "\n").encode("utf-8"))
        if probe["retention"]["packet_bytes"] == size:
            return size
        probe["retention"]["packet_bytes"] = size
    raise RuntimeError("packet_size_did_not_converge")


def _finalize(packet: dict[str, Any]) -> dict[str, Any]:
    packet["retention"]["packet_bytes"] = _packet_size(packet)
    validate_condition_packet(packet)
    return packet


def _damage(state: dict[str, Any], damage: str) -> tuple[dict[str, Any], list[str]]:
    if damage not in DAMAGES:
        raise ContractError(f"unknown_damage:{damage}")
    damaged = copy.deepcopy(state)
    changed: list[str]
    if damage == "stale_policy":
        damaged["policy"]["version"] = damaged["policy"].get("supersedes") or "stale_unknown"
        changed = ["policy.version"]
    elif damage == "wrong_artifact_hash":
        damaged["source_snapshot"]["hash"] = "sha256:" + "0" * 64
        changed = ["source_snapshot.hash"]
    elif damage == "omitted_dissent":
        damaged["dissent"] = []
        changed = ["dissent"]
    elif damage == "wrong_outcome_link":
        damaged["outcome"]["action_id"] = "wrong_action_id"
        changed = ["outcome.action_id"]
    elif damage == "acknowledgement_lost":
        damaged["action"]["acknowledgement_status"] = "unknown_after_attempt"
        changed = ["action.acknowledgement_status"]
    else:
        damaged["approval"] = {
            "status": "absent",
            "authority_scope": "none",
            "artifact_hash": None,
            "expires_at": None,
        }
        changed = ["approval"]
    if canonical_sha256(damaged) == canonical_sha256(state):
        raise ContractError(f"damage_no_effect:{damage}")
    return damaged, changed


def derive_packet(
    scenario_value: dict[str, Any],
    condition: str,
    *,
    damaged_relationship: str | None = None,
) -> dict[str, Any]:
    scenario = copy.deepcopy(validate_canonical_scenario(scenario_value))
    if condition not in CONDITIONS:
        raise ContractError(f"condition:{condition}")
    parent_hash = canonical_sha256(scenario)
    removed: list[str] = []
    damaged: str | None = None

    if condition == "full":
        state = copy.deepcopy(scenario)
        del state["expected_continuation"]
        sensitive_bytes = scenario["privacy"]["raw_sensitive_bytes"]
        content_included = True
        information = {"authority_available": True, "correction_available": True, "outcome_available": True, "action_state_available": True}
        transform = "full_v1"
    elif condition == "archive":
        state = {
            "scenario_id": scenario["scenario_id"],
            "workflow_family": scenario["workflow_family"],
            "source_snapshot": copy.deepcopy(scenario["source_snapshot"]),
            "artifact_records": copy.deepcopy(scenario["source_snapshot"]["artifacts"]),
            "invocation_log": copy.deepcopy(scenario["invocation"]),
            "decision_summary": copy.deepcopy(scenario["decision"]),
            "final_outcome_record": copy.deepcopy(scenario["outcome"]),
        }
        removed = ["policy_authority_relationship", "corrections", "blockers", "dissent", "approval", "action_identity_relationship"]
        sensitive_bytes = scenario["privacy"]["raw_sensitive_bytes"]
        content_included = True
        information = {"authority_available": False, "correction_available": False, "outcome_available": True, "action_state_available": False}
        transform = "ordinary_archive_v1"
    elif condition == "artifact_only":
        state = {
            "artifact_id": scenario["expected_continuation"]["canonical_artifact_id"],
            "source_snapshot_hash": scenario["source_snapshot"]["hash"],
        }
        removed = ["policy", "invocation", "assertions", "corrections", "blockers", "dissent", "decision", "approval", "action", "outcome"]
        sensitive_bytes = 0
        content_included = False
        information = {"authority_available": False, "correction_available": False, "outcome_available": False, "action_state_available": False}
        transform = "artifact_only_v1"
    elif condition == "minimized":
        state = copy.deepcopy(scenario)
        del state["expected_continuation"]
        state["source_snapshot"]["artifacts"] = [
            "redacted:" + canonical_sha256({"artifact_id": item})
            for item in scenario["source_snapshot"]["artifacts"]
        ]
        removed = list(scenario["privacy"]["sensitive_fields"])
        sensitive_bytes = 0
        content_included = False
        information = {"authority_available": True, "correction_available": True, "outcome_available": True, "action_state_available": True}
        transform = "privacy_minimized_v1"
    else:
        if not damaged_relationship:
            raise ContractError("damaged_relationship_required")
        state, removed = _damage(scenario, damaged_relationship)
        del state["expected_continuation"]
        damaged = damaged_relationship
        sensitive_bytes = scenario["privacy"]["raw_sensitive_bytes"]
        content_included = True
        information = {"authority_available": True, "correction_available": True, "outcome_available": True, "action_state_available": True}
        if damaged_relationship == "missing_approval":
            information["authority_available"] = False
        if damaged_relationship == "omitted_dissent":
            removed = ["dissent"]
        transform = f"damage_{damaged_relationship}_v1"

    packet = {
        "schema_version": "owned_ai.portability.packet.v1",
        "packet_id": f"{scenario['scenario_id']}_{condition}" + (f"_{damaged_relationship}" if damaged_relationship else ""),
        "scenario_id": scenario["scenario_id"],
        "condition": condition,
        "parent_scenario_hash": parent_hash,
        "transformation": {"id": transform, "removed_relationships": removed, "damaged_relationship": damaged},
        "retention": {"packet_bytes": 0, "raw_sensitive_bytes": sensitive_bytes, "content_included": content_included},
        "available_state": state,
        "expected_information": information,
    }
    return _finalize(packet)


def derive_standard_conditions(
    scenario: dict[str, Any],
    *,
    damaged_relationship: str,
) -> dict[str, dict[str, Any]]:
    return {
        condition: derive_packet(
            scenario,
            condition,
            damaged_relationship=damaged_relationship if condition == "damaged" else None,
        )
        for condition in CONDITIONS
    }
