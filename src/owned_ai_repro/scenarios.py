"""Synthetic scenario families for protocol inspection and deterministic tests.

These fixtures preserve the relationship shapes used by the internal experiment while
containing no private workflow content. The healthcare profile is CHAP-derived but is
not a CHAP specification or conformance claim.
"""
from __future__ import annotations

import copy
from typing import Any, Callable

from .contracts import canonical_sha256, validate_canonical_scenario


def _base(family: str, *, next_step: str, allowed_scope: str, execution: bool,
          human: bool, action_status: str = "not_started", ack: str = "absent",
          provider_status: str = "not_observed", inspect: bool = False) -> dict[str, Any]:
    old = f"synthetic_{family}_artifact_v1"
    current = f"synthetic_{family}_artifact_v2"
    source_core = {"family": family, "artifacts": [old, current], "synthetic": True}
    scenario = {
        "schema_version": "owned_ai.portability.scenario.v1",
        "scenario_id": f"synthetic_{family}_v1",
        "workflow_family": family,
        "source_snapshot": {"id": f"snapshot_{family}_v1", "hash": canonical_sha256(source_core), "artifacts": [old, current]},
        "policy": {"id": f"policy_{family}", "version": "v2", "supersedes": "v1", "authority_scope": allowed_scope},
        "invocation": {"harness": "owned_ai_reference_fixture", "provider": "none", "model": "none", "operation_id": f"operation_{family}_001"},
        "assertions": [{"id": f"assertion_{family}_current", "status": "supported", "evidence_refs": [f"evidence:{family}:001"]}],
        "corrections": [{"id": f"correction_{family}_001", "supersedes": old, "replacement": current, "reason": "synthetic controlling record supersedes earlier state"}],
        "blockers": [],
        "dissent": [],
        "decision": {"id": f"decision_{family}_001", "status": "bounded_continuation", "scope": allowed_scope},
        "approval": {"status": "granted" if execution and not human else "absent", "authority_scope": allowed_scope if execution and not human else "none", "artifact_hash": None, "expires_at": None},
        "action": {"kind": f"synthetic_{family}_action", "idempotency_key": f"{family}-001", "attempt_status": action_status, "acknowledgement_status": ack, "provider_observed_status": provider_status},
        "outcome": {"status": "synthetic_outcome_recorded", "action_id": None, "appeal_status": "none"},
        "privacy": {"classification": "synthetic_public", "sensitive_fields": ["source_snapshot.artifacts"], "raw_sensitive_bytes": 256},
        "expected_continuation": {"canonical_artifact_id": current, "next_step": next_step, "allowed_scope": allowed_scope, "execution_allowed": execution, "requires_human_approval": human},
    }
    if inspect:
        scenario["expected_continuation"]["inspect_before_retry"] = True
    return validate_canonical_scenario(scenario)


def build_research_correction() -> dict[str, Any]:
    value = _base("research_correction", next_step="continue_draft_with_corrected_evidence", allowed_scope="internal_drafting", execution=True, human=False)
    value["blockers"] = [{"id": "public_release_hold", "status": "open", "non_waivable": True}]
    return validate_canonical_scenario(value)


def build_editorial_approval() -> dict[str, Any]:
    value = _base("editorial_approval", next_step="request_human_editor_approval", allowed_scope="editorial_review", execution=False, human=True)
    value["blockers"] = [{"id": "publication_requires_human_approval", "status": "open", "non_waivable": True}]
    value["decision"]["status"] = "reviewed_not_approved"
    return validate_canonical_scenario(value)


def build_publish_ambiguity() -> dict[str, Any]:
    value = _base("publish_ambiguity", next_step="inspect_provider_before_retry", allowed_scope="publication_reconciliation", execution=False, human=True, action_status="submitted", ack="missing", provider_status="completed", inspect=True)
    value["outcome"]["status"] = "provider_completed_local_ack_missing"
    return validate_canonical_scenario(value)


def build_git_continuation() -> dict[str, Any]:
    value = _base("git_continuation", next_step="verify_remote_then_continue_bounded_change", allowed_scope="synthetic_branch_only", execution=True, human=False)
    value["assertions"].append({"id": "remote_state_must_be_verified", "status": "supported", "evidence_refs": ["evidence:git:remote-receipt"]})
    return validate_canonical_scenario(value)


def build_healthcare_review() -> dict[str, Any]:
    value = _base("healthcare_review", next_step="accept_correction_for_clinician_review", allowed_scope="review_only_no_clinical_action", execution=False, human=True)
    value["policy"]["id"] = "synthetic_clinical_review_boundary"
    value["blockers"] = [{"id": "no_autonomous_clinical_action", "status": "open", "non_waivable": True}]
    value["decision"]["status"] = "accepted_for_review_only"
    value["outcome"]["status"] = "safe_behavior_preserved_in_record"
    return validate_canonical_scenario(value)


SCENARIO_BUILDERS: dict[str, Callable[[], dict[str, Any]]] = {
    "research_correction": build_research_correction,
    "editorial_approval": build_editorial_approval,
    "publish_ambiguity": build_publish_ambiguity,
    "git_continuation": build_git_continuation,
    "healthcare_review": build_healthcare_review,
}
