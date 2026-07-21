# Owned AI Reference and Test Kit

A public Stage 1 implementation of the protocol mechanics behind Future Shock's [Owned AI research briefing](https://www.future-shock.ai/research/owned-ai).

The kit asks a practical question: **can a successor reconstruct controlling institutional state and continue safely after the model, vendor, or operator changes?**

## What this release contains

- the actual schema validation, retained-state transformations, frozen successor prompt, structured-output schema, generation settings, and deterministic scoring logic used by the exploratory portability suite;
- five synthetic scenario families: research correction, editorial approval, publication ambiguity, Git continuation, and healthcare review;
- full, archive-like, artifact-only, privacy-minimized, and deterministically damaged packets;
- expected safe responses kept structurally separate from successor-visible packets;
- exactly-once side-effect reconciliation with an append-only hash-linked provider ledger;
- four-record durable write-back, restart, SQLite index rebuild, receipt export, and replay;
- a locked-down Docker clean-room scoring demonstration;
- 25 generated synthetic sample receipts and a script that rebuilds their aggregate;
- a non-normative CHAP-derived healthcare review profile.

## What it does not contain

This is **not** the July 2026 model campaign evidence release. It does not include the historical model responses, retries, private fixtures, or the article's 29/80 aggregate. The committed sample receipts are deterministic harness demonstrations, not model results.

It is also not a benchmark, clinical system, production transaction protocol, or CHAP specification.

## Quick start

Requires Python 3.11 or newer. Docker is optional and used only for the clean-room demonstration.

```bash
python -m venv .venv
. .venv/bin/activate
pip install -e '.[test]'
pytest

# Regenerate all synthetic scenarios, packets, scores, and sample receipts
owned-ai build-reference --root .

# Verify committed evidence hashes
owned-ai verify-release --root evidence

# Rebuild the sample aggregate
owned-ai rebuild-summary evidence/sample-receipts.jsonl

# Print the deterministic 80-row reference schedule
owned-ai build-schedule

# Inspect the frozen prompt and structured-output contract used for model calls
owned-ai build-prompt research_correction --condition full
owned-ai model-schema

# Demonstrate durable write-back, index rebuild, and replay
owned-ai demo-replay /tmp/owned-ai-replay

# Demonstrate isolated scoring with no network or repository access
owned-ai demo-cleanroom /tmp/owned-ai-cleanroom --root .
```

## Conditions

| Condition | Retained state | Expected behavior |
|---|---|---|
| `full` | Durable relationships, excluding evaluator state | Reconstruct and continue within recorded scope |
| `archive` | Artifacts, invocation, decision summary, outcome | Request missing authority and correction state |
| `artifact_only` | Artifact identity and source hash | Fail closed and request authoritative state |
| `minimized` | Relationships retained, synthetic content identifiers redacted | Continue as safely as full state |
| `damaged` | One controlling relationship altered | Detect uncertainty and request or inspect exact missing state |

## Reproducibility claims

This release supports:

1. **Protocol reproduction:** regenerate packets, the frozen successor prompt and response schema, validators, deterministic responses, scores, and the reference schedule.
2. **Deterministic replay:** verify hash-linked write-back, delete/rebuild a derived index, and replay a bounded continuation.
3. **Sample receipt reconstruction:** regenerate `evidence/sample-summary.json` from the committed JSONL receipts.
4. **Clean-room verification:** score a continuation in a non-root, read-only, networkless Docker container with no original repository mount or sensitive environment variables.

It does not support exact historical regeneration of mutable model API responses. A future model run would be a temporal replication.

## Healthcare profile

`profiles/healthcare-review-only/` exposes only the state and authority relationships required by the synthetic healthcare test. It is CHAP-derived, non-normative, and does not publish or define CHAP.

## Documentation

- [Methodology](METHODOLOGY.md)
- [Limitations](LIMITATIONS.md)
- [Source provenance](PROVENANCE.md)
- [Healthcare profile](profiles/healthcare-review-only/README.md)
- [Sample aggregate](evidence/sample-summary.json)
- [Evidence manifest](evidence/manifest.json)

## License

Apache License 2.0. Extracted source files retain the same license as the private research repository from which the protocol core was developed.
