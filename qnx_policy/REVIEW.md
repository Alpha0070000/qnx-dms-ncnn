# Merge review — December 14, 2026

Reviewed base: `e0f6650`. Fixed code: `b636903`. This is an author-led code and
runtime review, not an independent safety assessment. Scope covers every new
implementation file, build/deployment scripts, evidence hashes, Python policy
semantics and public claims. The historical [initial results](RESULTS.md) and
their evidence are retained. Current evidence is in [review-evidence](review-evidence).

## Findings and fixes

| Finding | Resolution and evidence |
|---|---|
| Opening output on the input file truncates it, including aliases | Check filesystem identity before opening output in replay and publisher; host/QNX same-path, publisher JSON/config and QNX hardlink checks preserve source bytes |
| Malformed or overflowing final TSV integer could be accepted as EOF | Distinguish whitespace-only EOF before extraction; invalid final tokens now return nonzero on host and QNX |
| Onset used sequential subtractions rather than Python's baseline minus sum | Match the Python operation order; no feature weights, thresholds or perception changes |
| Finite profile inputs could overflow the derived onset | Validate all active-factor combinations; overflowing configurations are rejected |
| Deployment runner could read an earlier service.log and select an obsolete PID | Generate a unique readiness log per run and avoid signaling an exited SSH service channel; final harness run completes normally |

The protected Python reference, perception, calibration and evaluation sources
remain byte-identical. No test material is used for tuning.

## Validation

- Original regression suite: **95 tests pass** in the existing OpenCV-enabled
  host environment. The first attempt with the base Anaconda interpreter
  passed its available tests but failed importing two cv2-dependent modules.
  Rerunning the complete suite with the existing project environment passed.
- Host C++ input checks and QNX input checks pass. They include malformed
  JSON, duplicate frames, EOF errors and overflowing profiles.
- Host CLI checks: 3 pass. QNX CLI checks: 6 pass, including input/output
  aliases. Full commands/results are in `review-cli.host.json` and
  `review-cli.guest.json`.
- Expanded Python/C++ parity: **9 cases, 3,052 frames per execution path**.
  Host, direct QNX and native IPC paths have exact ordered states/actions.
  Maximum absolute difference across eleven numeric features is
  **7.105427357601002e-15** (tolerance 1e-9). The three added synthetic cases
  cover night/hot/city jointly, daytime heat, and the precursor threshold edge.
- **25 protocol/lifecycle assertions pass** on the guest, including suspend,
  death, restart, idle reset, owner/session/sequence checks and SEND/REPLY
  timeouts. This count includes setup assertions.
- Fresh unchanged QNX perception → FIFO adapter → native IPC → policy:
  **52 frames, normal exit 0**, matching Python policy outputs. This run uses
  the reviewed C++ binaries. The later readiness-log change affects only the
  deployment harness, which was rerun with all nine IPC cases afterward.
- slog2 records are retrieved and service shutdown returns 0.
- All **182 protected files** remain unchanged. No new independent RGB media,
  images or labels are accessed. The [audit](review-evidence/audit.json)
  records source, binary and evidence hashes with canonical LF text.

Environment: QNX 8.0 x86_64 in Windows-native QEMU 11.0.3 **TCG software
emulation**, 8 virtual CPUs, 4 GiB. Existing ncnn perception uses its
scalar/SSE2 single-thread build. Raw inference/timeout timings characterize
this emulated run only and do not establish hardware performance or deadlines.

## Merge conclusion and limits

No unresolved blocker was found within this reviewed prototype scope after
the listed fixes and regression checks. The evidence supports merging the
QNX-local policy/IPC extension while retaining the frozen submission tag.

The original perception still emits its batch after inference. This is not
live camera-to-warning operation. Profile training remains host Python and
imports synthetic parameters. The driver reply and tool effects are scripted
or simulated. Blink reliability, fatigue accuracy, causal intervention benefit,
real hardware timing, autonomous supervision and local profile learning remain
unvalidated or unimplemented. Signal-quality display does not add new policy
gating. The resource-manager interface `/dev/dms` remains future work.

This review does not establish production security, real-time safety, formal
equivalence for every possible input, or exactly-once side effects across a
crash. Timeouts produce monitoring-unavailable errors and require a new
session. No existing independent holdout is reopened to improve results.
