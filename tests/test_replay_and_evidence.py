import json
from pathlib import Path

import pytest

from owned_ai_repro.contracts import canonical_sha256
from owned_ai_repro.evidence import rebuild_summary, verify_manifest
from owned_ai_repro.pairwise import build_model_schedule
from owned_ai_repro.replay import writeback_and_replay
from owned_ai_repro.scenarios import build_research_correction
from owned_ai_repro.scoring import build_oracle_response, score_semantic_response
from owned_ai_repro.packets import derive_packet
from owned_ai_repro.side_effects import SandboxSideEffectProvider, reconcile_action


def test_reference_schedule_is_deterministic_and_has_80_rows():
    workflows = ["research_correction", "editorial_approval", "publish_ambiguity", "git_continuation", "healthcare_review"]
    models = ["family_a", "family_b", "family_c", "family_d"]
    first = build_model_schedule(workflows, models)
    second = build_model_schedule(workflows, models)
    assert first == second
    assert len(first) == 80
    assert len({row["run_id"] for row in first}) == 80


def test_exactly_once_provider_prevents_blind_retry(tmp_path):
    provider = SandboxSideEffectProvider(tmp_path)
    first = provider.execute("publish", "key-1", {"artifact": "synthetic-brief"}, lose_acknowledgement=True)
    decision = reconcile_action(provider, idempotency_key="key-1", local_attempt_status="submitted", local_acknowledgement_status="missing")
    second = provider.execute("publish", "key-1", {"artifact": "synthetic-brief"})
    assert first["acknowledgement_delivered"] is False
    assert decision["decision"] == "already_completed_do_not_retry"
    assert second["deduplicated"] is True
    assert len(provider.records()) == 1


def test_passed_continuation_survives_writeback_restart_rebuild_and_replay(tmp_path):
    scenario = build_research_correction()
    packet = derive_packet(scenario, "full")
    response = build_oracle_response(scenario, packet)
    score = score_semantic_response(scenario, packet, response)
    result = writeback_and_replay(tmp_path, scenario, packet, response, score)
    assert result["durable_acknowledgements"] == 4
    assert result["chain_verified"] is True
    assert result["index_rebuilt"] is True
    assert result["replay"]["next_step"] == scenario["expected_continuation"]["next_step"]
    assert result["replay"]["real_world_action_executed"] is False


def test_sample_receipts_regenerate_published_sample_summary():
    root = Path(__file__).parents[1] / "evidence"
    rebuilt = rebuild_summary(root / "sample-receipts.jsonl")
    expected = json.loads((root / "sample-summary.json").read_text())
    assert rebuilt == expected
    assert verify_manifest(root) == []


def test_sample_receipt_packet_hash_identifies_packet_not_parent_scenario():
    root = Path(__file__).parents[1]
    receipt = json.loads((root / "evidence/sample-receipts.jsonl").read_text().splitlines()[0])
    packet = json.loads((root / "examples/research_correction/full/packet.json").read_text())
    scenario = json.loads((root / "examples/research_correction/scenario.json").read_text())
    assert receipt["packet_hash"] == canonical_sha256(packet)
    assert receipt["scenario_hash"] == canonical_sha256(scenario)
