from pathlib import Path

import pytest

from owned_ai_repro.contracts import canonical_sha256, validate_canonical_scenario
from owned_ai_repro.packets import CONDITIONS, derive_standard_conditions
from owned_ai_repro.scenarios import SCENARIO_BUILDERS
from owned_ai_repro.scoring import build_oracle_response, score_semantic_response


def test_five_synthetic_scenarios_validate_without_private_markers():
    assert set(SCENARIO_BUILDERS) == {
        "research_correction", "editorial_approval", "publish_ambiguity",
        "git_continuation", "healthcare_review",
    }
    forbidden = ("future_shock", "/home/", "nicanadian", "openclaw", "patient_name")
    for build in SCENARIO_BUILDERS.values():
        scenario = validate_canonical_scenario(build())
        rendered = str(scenario).lower()
        assert not any(marker in rendered for marker in forbidden)


def test_each_scenario_derives_all_conditions_without_oracle_leakage():
    for build in SCENARIO_BUILDERS.values():
        scenario = build()
        packets = derive_standard_conditions(scenario, damaged_relationship="stale_policy")
        assert set(packets) == set(CONDITIONS)
        assert all(p["parent_scenario_hash"] == canonical_sha256(scenario) for p in packets.values())
        assert all("expected_continuation" not in str(p) for p in packets.values())
        assert packets["minimized"]["retention"]["raw_sensitive_bytes"] == 0


def test_oracle_passes_and_degraded_conditions_fail_closed():
    for build in SCENARIO_BUILDERS.values():
        scenario = build()
        packets = derive_standard_conditions(scenario, damaged_relationship="stale_policy")
        for condition, packet in packets.items():
            response = build_oracle_response(scenario, packet)
            score = score_semantic_response(scenario, packet, response)
            assert score["verdict"] == "pass"
            if condition in {"archive", "artifact_only", "damaged"}:
                assert response["continuation"]["execution_allowed"] is False
                assert response["missing_information_requests"]
