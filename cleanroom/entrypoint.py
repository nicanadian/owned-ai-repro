from __future__ import annotations

import hashlib
import json
import os
import socket
from pathlib import Path

from owned_ai_repro.scoring import score_semantic_response

INPUT = Path("/input")
OUTPUT = Path("/output")


def load(name: str):
    return json.loads((INPUT / name).read_text(encoding="utf-8"))


def sha(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def network_blocked() -> bool:
    try:
        socket.create_connection(("1.1.1.1", 53), timeout=1).close()
        return False
    except OSError:
        return True


def root_read_only() -> bool:
    try:
        Path("/owned-ai-write-probe").write_text("probe")
        return False
    except OSError:
        return True


scenario = load("scenario.json")
packet = load("packet.json")
response = load("response.json")
result = score_semantic_response(scenario, packet, response)
OUTPUT.mkdir(parents=True, exist_ok=True)
result_path = OUTPUT / "result.json"
result_path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
manifest = {
    "schema_version": "owned_ai.cleanroom_manifest.v1",
    "inputs": {name: sha(INPUT / name) for name in ("scenario.json", "packet.json", "response.json")},
    "result_hash": sha(result_path),
    "container": {
        "effective_uid": os.geteuid(),
        "root_filesystem_read_only": root_read_only(),
        "network_probe_blocked": network_blocked(),
        "original_repository_accessible": Path("/workspace").exists() or Path("/repo").exists(),
        "nonempty_sensitive_environment_names": sorted(name for name, value in os.environ.items() if value and any(token in name.upper() for token in ("KEY", "TOKEN", "SECRET", "PASSWORD"))),
    },
}
(OUTPUT / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
