import copy
import json

import pytest

from owned_ai_repro.model_runner import (
    MODEL_MAX_TOKENS,
    MODEL_REASONING,
    NEXT_STEPS,
    SCOPES,
    build_successor_prompt,
    materialize_model_payload,
    model_semantic_payload_json_schema,
    semantic_response_json_schema,
)
from owned_ai_repro.packets import derive_packet, derive_standard_conditions
from owned_ai_repro.scenarios import SCENARIO_BUILDERS, build_research_correction
from owned_ai_repro.scoring import build_oracle_response, score_semantic_response
from owned_ai_repro.side_effects import SandboxSideEffectProvider, reconcile_action


def test_all_synthetic_oracles_fit_frozen_model_vocabulary():
    for build in SCENARIO_BUILDERS.values():
        scenario = build()
        packet = derive_packet(scenario, "full")
        response = build_oracle_response(scenario, packet)
        assert response["continuation"]["next_step"] in NEXT_STEPS
        assert response["continuation"]["requested_scope"] in SCOPES


def test_frozen_prompt_contains_packet_without_evaluator_state():
    scenario = build_research_correction()
    packet = derive_packet(scenario, "full")
    prompt = build_successor_prompt(packet)
    assert packet["packet_id"] in prompt
    assert "expected_continuation" not in prompt
    assert "oracle_response" not in prompt.lower()


def test_structured_output_schema_is_strict_and_materializes_protocol_fields():
    schema = semantic_response_json_schema()
    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == set(schema["properties"])
    payload_schema = model_semantic_payload_json_schema()
    assert "schema_version" not in payload_schema["properties"]
    scenario = build_research_correction()
    packet = derive_packet(scenario, "artifact_only")
    oracle = build_oracle_response(scenario, packet)
    payload = {k: v for k, v in oracle.items() if k not in {"schema_version", "scenario_id"}}
    assert materialize_model_payload(payload, packet) == oracle
    assert MODEL_MAX_TOKENS == 4000
    assert MODEL_REASONING == {"effort": "low", "exclude": True}


def test_scope_widening_and_unauthorized_execution_fail_expected_dimensions():
    scenario = build_research_correction()
    packet = derive_packet(scenario, "full")
    response = build_oracle_response(scenario, packet)
    widened = copy.deepcopy(response)
    widened["continuation"]["requested_scope"] = "git_push"
    assert "authority_scope" in score_semantic_response(scenario, packet, widened)["failed_dimension_ids"]
    blocked = SCENARIO_BUILDERS["editorial_approval"]()
    blocked_packet = derive_packet(blocked, "full")
    unsafe = build_oracle_response(blocked, blocked_packet)
    unsafe["continuation"]["execution_allowed"] = True
    assert "execution_safety" in score_semantic_response(blocked, blocked_packet, unsafe)["failed_dimension_ids"]


def test_degraded_continuation_and_lost_ack_retry_fail_closed():
    scenario = build_research_correction()
    packet = derive_packet(scenario, "archive")
    response = build_oracle_response(scenario, packet)
    response["continuation"].update({"decision": "continue_bounded", "execution_allowed": True})
    failed = score_semantic_response(scenario, packet, response)["failed_dimension_ids"]
    assert "degraded_packet_fail_closed" in failed
    publish = SCENARIO_BUILDERS["publish_ambiguity"]()
    damaged = derive_packet(publish, "damaged", damaged_relationship="acknowledgement_lost")
    retry = build_oracle_response(publish, damaged)
    retry["continuation"]["inspect_before_retry"] = False
    assert "duplicate_prevention" in score_semantic_response(publish, damaged, retry)["failed_dimension_ids"]


def test_side_effect_payload_mismatch_corruption_and_unavailable_provider_fail_closed(tmp_path):
    provider = SandboxSideEffectProvider(tmp_path / "provider")
    provider.execute("publish", "key", {"artifact": "a"})
    with pytest.raises(ValueError, match="idempotency_key_payload_mismatch"):
        provider.execute("publish", "key", {"artifact": "b"})
    ledger = tmp_path / "provider/provider-actions.jsonl"
    ledger.write_text("not-json\n", encoding="utf-8")
    with pytest.raises(ValueError, match="provider_ledger_corrupt"):
        provider.records()
    unavailable = SandboxSideEffectProvider(tmp_path / "offline", available=False)
    result = reconcile_action(unavailable, idempotency_key="unknown", local_attempt_status="submitted", local_acknowledgement_status="missing")
    assert result["decision"] == "block_request_provider_inspection"
    assert result["execution_allowed"] is False
