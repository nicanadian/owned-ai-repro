# Provenance

The Stage 1 kit was extracted from the private `agent-coordination-research` repository at commit:

```text
d9b940d550946a322f1f516d23929afdaf850a71
```

The source repository is licensed under Apache License 2.0.

## Byte-identical extracted modules

The following public files were copied without semantic modification:

| Public file | Private source path |
|---|---|
| `src/owned_ai_repro/contracts.py` | `dao-lab/dao_lab/portability_suite/contracts.py` |
| `src/owned_ai_repro/packets.py` | `dao-lab/dao_lab/portability_suite/packets.py` |
| `src/owned_ai_repro/scoring.py` | `dao-lab/dao_lab/portability_suite/scoring.py` |
| `src/owned_ai_repro/model_runner.py` | `dao-lab/dao_lab/portability_suite/model_runner.py` |
| `src/owned_ai_repro/side_effects.py` | `dao-lab/dao_lab/portability_suite/side_effects.py` |
| `src/owned_ai_repro/pairwise.py` | `dao-lab/dao_lab/portability_suite/pairwise.py` |

## Public adapters

The following components implement the same public behavior without private dependencies:

- `scenarios.py` replaces private fixture loaders and institutional source material with synthetic relationship-preserving scenarios.
- `replay.py` replaces the private audit daemon adapter with a standalone hash-linked JSONL ledger and rebuildable SQLite index.
- `cleanroom.py` relocates monorepo-specific Docker paths into the standalone repository.
- `evidence.py` provides sample receipt aggregation and manifest verification for the public kit.

## Intentionally excluded

- private Future Shock fixtures and source bundles;
- raw historical model responses and retries;
- the 1,029-artifact campaign tree;
- provider credentials and request metadata;
- internal CHAP lifecycle implementation;
- private audit-daemon integration;
- local repository paths and unpublished editorial state.

The healthcare profile is a synthetic, non-normative adapter. It does not publish or define CHAP.
