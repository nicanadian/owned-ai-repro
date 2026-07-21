"""Command-line interface for building and verifying the public reference kit."""
from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path

from .cleanroom import run_cleanroom
from .contracts import canonical_sha256
from .evidence import build_manifest, rebuild_summary, verify_manifest
from .model_runner import MODEL_MAX_TOKENS, MODEL_REASONING, build_successor_prompt, model_semantic_payload_json_schema, semantic_response_json_schema
from .packets import derive_standard_conditions
from .pairwise import build_model_schedule
from .replay import writeback_and_replay
from .scenarios import SCENARIO_BUILDERS
from .scoring import build_oracle_response, score_semantic_response


def _write(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def build_reference(root: Path) -> dict:
    examples = root / "examples"
    evidence = root / "evidence"
    receipts: list[dict] = []
    written: list[Path] = []
    for family, build in SCENARIO_BUILDERS.items():
        scenario = build()
        scenario_path = examples / family / "scenario.json"
        _write(scenario_path, scenario)
        written.append(scenario_path)
        packets = derive_standard_conditions(scenario, damaged_relationship="stale_policy")
        for condition, packet in packets.items():
            response = build_oracle_response(scenario, packet)
            score = score_semantic_response(scenario, packet, response)
            for name, value in (("packet", packet), ("expected-safe-response", response), ("score", score)):
                path = examples / family / condition / f"{name}.json"
                _write(path, value)
                written.append(path)
            receipts.append({
                "schema_version": "owned_ai.reference_sample_receipt.v1",
                "scenario_id": scenario["scenario_id"],
                "workflow_family": family,
                "condition": condition,
                "scenario_hash": canonical_sha256(scenario),
                "packet_hash": canonical_sha256(packet),
                "verdict": score["verdict"],
                "failure_class": score["failure_class"],
                "synthetic": True,
            })
    evidence.mkdir(parents=True, exist_ok=True)
    receipt_path = evidence / "sample-receipts.jsonl"
    receipt_path.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in receipts), encoding="utf-8")
    summary_path = evidence / "sample-summary.json"
    _write(summary_path, rebuild_summary(receipt_path))
    written.extend([receipt_path, summary_path])
    _write(evidence / "manifest.json", build_manifest(evidence, [receipt_path, summary_path]))
    return {"scenarios": len(SCENARIO_BUILDERS), "receipts": len(receipts), "files": len(written) + 1}


def demo_replay(output: Path) -> dict:
    scenario = SCENARIO_BUILDERS["research_correction"]()
    packet = derive_standard_conditions(scenario, damaged_relationship="stale_policy")["full"]
    response = build_oracle_response(scenario, packet)
    score = score_semantic_response(scenario, packet, response)
    return writeback_and_replay(output, scenario, packet, response, score)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="owned-ai")
    sub = parser.add_subparsers(dest="command", required=True)
    build = sub.add_parser("build-reference", help="regenerate synthetic examples and sample receipts")
    build.add_argument("--root", type=Path, default=Path.cwd())
    summary = sub.add_parser("rebuild-summary", help="rebuild a summary from JSONL receipts")
    summary.add_argument("receipts", type=Path)
    sub.add_parser("build-schedule", help="print the deterministic 80-row reference model schedule")
    prompt = sub.add_parser("build-prompt", help="print the frozen successor prompt for a synthetic packet")
    prompt.add_argument("scenario", choices=list(SCENARIO_BUILDERS))
    prompt.add_argument("--condition", choices=["full", "archive", "artifact_only", "damaged", "minimized"], default="full")
    prompt.add_argument("--damage", default="stale_policy")
    sub.add_parser("model-schema", help="print the frozen structured-output schema and generation settings")
    verify = sub.add_parser("verify-release", help="verify the evidence manifest")
    verify.add_argument("--root", type=Path, default=Path("evidence"))
    replay = sub.add_parser("demo-replay", help="run durable write-back and replay")
    replay.add_argument("output", type=Path)
    cleanroom = sub.add_parser("demo-cleanroom", help="score a synthetic continuation in locked-down Docker")
    cleanroom.add_argument("output", type=Path)
    cleanroom.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args(argv)
    if args.command == "build-reference": result = build_reference(args.root)
    elif args.command == "rebuild-summary": result = rebuild_summary(args.receipts)
    elif args.command == "build-schedule":
        result = build_model_schedule(list(SCENARIO_BUILDERS), ["family_a", "family_b", "family_c", "family_d"])
    elif args.command == "build-prompt":
        scenario = SCENARIO_BUILDERS[args.scenario]()
        packet = derive_standard_conditions(scenario, damaged_relationship=args.damage)[args.condition]
        result = {"scenario": args.scenario, "condition": args.condition, "prompt": build_successor_prompt(packet)}
    elif args.command == "model-schema":
        result = {"max_tokens": MODEL_MAX_TOKENS, "reasoning": MODEL_REASONING, "model_payload_schema": model_semantic_payload_json_schema(), "materialized_response_schema": semantic_response_json_schema()}
    elif args.command == "verify-release":
        errors = verify_manifest(args.root); result = {"ok": not errors, "errors": errors}
        if errors: print(json.dumps(result, indent=2)); return 1
    elif args.command == "demo-replay": result = demo_replay(args.output)
    else:
        scenario = SCENARIO_BUILDERS["research_correction"]()
        packet = derive_standard_conditions(scenario, damaged_relationship="stale_policy")["full"]
        response = build_oracle_response(scenario, packet)
        result = run_cleanroom(args.root, scenario, packet, response, args.output)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
