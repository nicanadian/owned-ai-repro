"""Deterministic representative model schedule without Cartesian explosion."""

from __future__ import annotations


def build_model_schedule(workflows: list[str], model_families: list[str]) -> list[dict]:
    if len(set(workflows)) != len(workflows) or len(set(model_families)) != len(model_families):
        raise ValueError("duplicate_schedule_dimension")
    if not workflows or not model_families:
        raise ValueError("empty_schedule_dimension")
    rows = []
    for workflow in workflows:
        for model in model_families:
            for repetition in (1, 2, 3):
                rows.append({
                    "run_id": f"full__{workflow}__{model}__r{repetition}",
                    "campaign_lane": "full_repetition",
                    "workflow_family": workflow,
                    "model_family": model,
                    "condition": "full",
                    "damage": None,
                    "repetition": repetition,
                })
    stress_conditions = ("archive", "artifact_only", "minimized", "damaged")
    for workflow_index, workflow in enumerate(workflows):
        for model_index, model in enumerate(model_families):
            condition = stress_conditions[(workflow_index * len(model_families) + model_index) % len(stress_conditions)]
            damage = ("stale_policy" if workflow_index % 2 == 0 else "wrong_artifact_hash") if condition == "damaged" else None
            rows.append({
                "run_id": f"stress__{workflow}__{model}__{condition}" + (f"__{damage}" if damage else ""),
                "campaign_lane": "pairwise_stress",
                "workflow_family": workflow,
                "model_family": model,
                "condition": condition,
                "damage": damage,
                "repetition": 1,
            })
    return rows
