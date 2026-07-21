"""Host-side locked-down Docker clean-room runner."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from .contracts import validate_canonical_scenario, validate_condition_packet


class CleanroomError(RuntimeError):
    pass


def _write(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _sha(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def run_cleanroom(repo_root: Path, scenario_value: dict, packet_value: dict, response_value: dict, output_root: Path) -> dict:
    repo_root = Path(repo_root).resolve()
    scenario = validate_canonical_scenario(scenario_value)
    packet = validate_condition_packet(packet_value)
    if shutil.which("docker") is None:
        raise CleanroomError("docker_unavailable")
    output_root = Path(output_root).resolve()
    output_root.mkdir(parents=True, exist_ok=True)
    if any(output_root.iterdir()):
        raise CleanroomError("output_directory_must_be_empty")
    os.chmod(output_root, 0o777)
    digest = hashlib.sha256()
    for rel in ("cleanroom/Dockerfile", "cleanroom/entrypoint.py", "src/owned_ai_repro/contracts.py", "src/owned_ai_repro/scoring.py"):
        digest.update((repo_root / rel).read_bytes())
    image = "owned-ai-reference-cleanroom:" + digest.hexdigest()[:16]
    if subprocess.run(["docker", "image", "inspect", image], capture_output=True).returncode != 0:
        built = subprocess.run(["docker", "build", "--pull", "-t", image, "-f", str(repo_root / "cleanroom/Dockerfile"), str(repo_root)], text=True, capture_output=True, timeout=600)
        if built.returncode:
            raise CleanroomError("build_failed:" + built.stderr[-1000:])
    with tempfile.TemporaryDirectory(prefix="owned-ai-cleanroom-") as td:
        input_root = Path(td)
        for name, value in (("scenario.json", scenario), ("packet.json", packet), ("response.json", response_value)):
            _write(input_root / name, value); os.chmod(input_root / name, 0o444)
        os.chmod(input_root, 0o755)
        cmd = ["docker", "run", "--rm", "--network", "none", "--read-only", "--user", "65532:65532", "--cap-drop", "ALL", "--security-opt", "no-new-privileges", "--tmpfs", "/tmp:rw,noexec,nosuid,size=16m", "--env", "GPG_KEY=", "--mount", f"type=bind,src={input_root},dst=/input,readonly", "--mount", f"type=bind,src={output_root},dst=/output", image]
        ran = subprocess.run(cmd, text=True, capture_output=True, timeout=120)
        if ran.returncode:
            raise CleanroomError("run_failed:" + (ran.stderr or ran.stdout)[-1000:])
        hashes = {name: _sha(input_root / name) for name in ("scenario.json", "packet.json", "response.json")}
    result_path, manifest_path = output_root / "result.json", output_root / "manifest.json"
    result, manifest = json.loads(result_path.read_text()), json.loads(manifest_path.read_text())
    controls = manifest["container"]
    if manifest["inputs"] != hashes or manifest["result_hash"] != _sha(result_path):
        raise CleanroomError("manifest_integrity_failed")
    if not (controls["effective_uid"] != 0 and controls["root_filesystem_read_only"] and controls["network_probe_blocked"] and not controls["original_repository_accessible"] and controls["nonempty_sensitive_environment_names"] == []):
        raise CleanroomError("isolation_controls_failed")
    return {"result": result, "manifest": manifest, "image": image}
