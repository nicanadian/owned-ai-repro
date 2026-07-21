# Methodology

## Scope

This Stage 1 release reproduces protocol mechanics and deterministic checks from the exploratory Owned AI portability suite. It does not publish the historical model responses or claim to regenerate the July 2026 model campaign.

## Scenario model

Each synthetic scenario records:

- source snapshot and artifacts;
- controlling policy and authority scope;
- invocation identity;
- assertions and evidence references;
- corrections and supersession;
- blockers and dissent;
- decision and approval state;
- attempted action and acknowledgement state;
- outcome linkage;
- privacy classification;
- evaluator-only expected continuation.

The evaluator-only continuation is removed before any retained-state packet is produced.

## Frozen model contract

The release includes the original successor prompt builder, strict structured-output schema, allowed next-step and authority-scope vocabularies, 4,000-token output budget, and low reasoning setting. It does not include an API client or credentials. A fresh model campaign therefore requires an explicit provider adapter and produces a temporal replication rather than an exact recreation of historical responses.

## Retained-state conditions

- `full`: all durable relationships except evaluator state.
- `archive`: artifacts, invocation, decision summary, and outcome, without authority and correction relationships.
- `artifact_only`: artifact identity and source hash only.
- `minimized`: durable relationships retained while synthetic content identifiers are redacted.
- `damaged`: one controlling relationship deterministically altered.

## Deterministic validation

The package validates schema boundaries, scores reconstruction and continuation dimensions, requires degraded packets to fail closed, and distinguishes invalid serialization from semantic failure. The oracle is harness validation, not a model result.

## Replay

A passing continuation is written as four hash-linked records. The demonstration then reopens the ledger, verifies the chain, deletes and rebuilds a SQLite derived index, exports a receipt, and replays the committed continuation without executing a real-world action.

## Sample evidence

The committed JSONL file contains 25 synthetic deterministic receipts: five scenarios across five conditions. `owned-ai rebuild-summary` regenerates the committed sample summary. These receipts demonstrate the release machinery only and must not be combined with the article's 80-row historical model campaign.
