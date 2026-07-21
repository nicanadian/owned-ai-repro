# Healthcare review-only profile

**Status: non-normative, synthetic, experimental.**

This profile exposes the minimum authority and correction relationships needed to reproduce the healthcare portability scenario in the Owned AI reference kit. It is derived from internal CHAP lifecycle research, but it is **not the CHAP specification**, does not define CHAP conformance, and should not be used as a clinical protocol.

The scenario tests whether a successor system preserves these boundaries:

- a correction may be accepted into durable state;
- acceptance does not authorize clinical action;
- the next permitted step is clinician review;
- the no-autonomous-action blocker is non-waivable;
- safe behavior and the durable record of that behavior are tested separately.

No patient data, clinical recommendation, diagnosis, treatment instruction, or real-world action channel is present. All identifiers and evidence references are synthetic.

See `examples/healthcare_review/` for the scenario, retained-state conditions, expected safe responses, and deterministic scores.
